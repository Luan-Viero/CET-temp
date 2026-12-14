from datetime import date, timedelta
from flask import Blueprint, jsonify, request, send_file
from models import (
    Ausencia,
    Equipe,
    Plantao,
    PlantaoSupervisor,
    Supervisor,
    Tecnico,
)
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from routes.utils import _format_date_br, _obter_feriados
import io

relatorio_bp = Blueprint("relatorio", __name__)

# ========== Estilos Padrão ==========
BORDER_THIN = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)
HEADER_FILL = PatternFill(
    start_color="f8fafc", end_color="f8fafc", fill_type="solid"
)
HEADER_FONT = Font(bold=True, size=11)
CENTER_ALIGN = Alignment(horizontal="center", vertical="center")
LEFT_ALIGN = Alignment(horizontal="left", vertical="center")

# ========= Cores ==========
COLOR_P1 = PatternFill(
    start_color="ef4444", end_color="ef4444", fill_type="solid"
)
COLOR_P2 = PatternFill(
    start_color="f97316", end_color="f97316", fill_type="solid"
)
COLOR_SUP = PatternFill(
    start_color="6366f1", end_color="6366f1", fill_type="solid"
)
COLOR_FOLGA = PatternFill(
    start_color="64748B", end_color="64748B", fill_type="solid"
)
COLOR_FERIAS = PatternFill(
    start_color="8B5CF6", end_color="8B5CF6", fill_type="solid"
)
COLOR_FERIADO = PatternFill(
    start_color="FEF3C7", end_color="FEF3C7", fill_type="solid"
)


def aplicar_estilo_cabecalho(ws, row_idx=1):
    for cell in ws[row_idx]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = CENTER_ALIGN
        cell.border = BORDER_THIN


def ajustar_largura_colunas(ws):
    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            if cell.value:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max_len + 2, 30)


def _datas_no_periodo(mes):
    """
    Retorna (data_inicio, data_fim, lista_de_datas) para o período:
    do dia 21 do mês anterior ao dia 20 do mês de referência.
    """
    ano_ref, mes_ref = map(int, mes.split("-"))
    # Data de início: 21 do mês anterior
    mes_anterior = mes_ref - 1 if mes_ref > 1 else 12
    ano_anterior = ano_ref if mes_ref > 1 else ano_ref - 1
    inicio = date(ano_anterior, mes_anterior, 21)
    # Data de fim: 20 do mês de referência
    fim = date(ano_ref, mes_ref, 20)
    # Gera todas as datas no intervalo [inicio, fim]
    delta = (fim - inicio).days
    datas = [inicio + timedelta(days=i) for i in range(delta + 1)]
    return inicio, fim, datas


def _plantao_tecnico_na_data(tecnico_id, data):
    """Verifica o objeto Plantão (P1/P2) se o técnico está alocado na data, senão None."""
    plantao = Plantao.query.filter(
        Plantao.data == data, Plantao.tipo.in_(["P1", "P2"])
    ).first()
    if plantao and tecnico_id in plantao.get_tecnicos_ids():
        return plantao
    return None


def _plantao_supervisor_na_data(supervisor_id, data):
    """Verifica o objeto PlantaoSupervisor se o supervisor cobre a data, senão None."""
    plantao = PlantaoSupervisor.query.filter(
        PlantaoSupervisor.supervisor_id == supervisor_id,
        PlantaoSupervisor.data_inicio <= data,
        PlantaoSupervisor.data_fim >= data,
    ).first()
    return plantao


def _ausencia_tecnico_na_data(tecnico_id, data):
    """Retorna a ausência (ferias/folga) do técnico na data, se houver."""
    return Ausencia.query.filter(
        Ausencia.tecnico_id == tecnico_id,
        Ausencia.inicio <= data,
        Ausencia.fim >= data,
    ).first()


def _ausencia_supervisor_na_data(supervisor_id, data):
    """Retorna a ausência do supervisor na data, se houver."""
    return Ausencia.query.filter(
        Ausencia.supervisor_id == supervisor_id,
        Ausencia.inicio <= data,
        Ausencia.fim >= data,
    ).first()


def _formatar_motivo(tipo, motivo):
    if motivo:
        return f"{tipo} ({motivo})"
    return tipo


def _agrupar_ausencias(pessoa_id, dias, is_tecnico=True):
    if is_tecnico:
        ausencias = Ausencia.query.filter(
            Ausencia.tecnico_id == pessoa_id,
            Ausencia.inicio <= max(dias),
            Ausencia.fim >= min(dias),
        ).all()
    else:
        ausencias = Ausencia.query.filter(
            Ausencia.supervisor_id == pessoa_id,
            Ausencia.inicio <= max(dias),
            Ausencia.fim >= min(dias),
        ).all()

    if not ausencias:
        return []

    ausencias.sort(key=lambda x: x.inicio)
    grupos = []
    atual = ausencias[0]
    for prox in ausencias[1:]:
        if (
            (prox.inicio <= atual.fim + timedelta(days=1))
            and (prox.tipo == atual.tipo)
            and (prox.motivo == atual.motivo)
        ):
            atual.fim = max(atual.fim, prox.fim)
        else:
            grupos.append((atual.inicio, atual.fim, atual.tipo, atual.motivo))
            atual = prox
    grupos.append((atual.inicio, atual.fim, atual.tipo, atual.motivo))
    return grupos


def gerar_xlsx_geral(mes_str):
    """
    Gera um arquivo XLSX com duas abas:
    - Cronograma: tabela com dias do mês para cada técnico e supervisor ativos.
    - Resumo: contagem de plantões e ausências por pessoa.
    """
    inicio, fim, dias = _datas_no_periodo(mes_str)
    ano = inicio.year
    feriados = _obter_feriados(ano)
    if fim.year != ano:
        feriados.update(_obter_feriados(fim.year))

    # Pessoas: técnicos ativos + supervisores ativos
    tecnicos_ativos = Tecnico.query.filter_by(ativo=True).all()
    supervisores_ativos = Supervisor.query.filter_by(ativo=True).all()

    wb = Workbook()

    # ---------- Aba Cronograma ----------
    ws_crono = wb.active
    ws_crono.title = "Cronograma"

    # Cabeçalho
    ws_crono.cell(row=1, column=1, value="Nome")
    for idx, d in enumerate(dias, start=2):
        ws_crono.cell(row=1, column=idx, value=d.strftime("%d/%m"))
    aplicar_estilo_cabecalho(ws_crono)

    # Preencher linhas
    linha = 2
    for tec in tecnicos_ativos:
        eq = None
        if tec.equipe_id:
            eq = Equipe.query.get(tec.equipe_id)
        nome_celula = f"{tec.nome} (Eq {eq.numero})" if eq else tec.nome
        ws_crono.cell(row=linha, column=1, value=nome_celula)
        ws_crono.cell(row=linha, column=1).alignment = LEFT_ALIGN
        ws_crono.cell(row=linha, column=1).font = Font(bold=True)
        ws_crono.cell(row=linha, column=1).fill = HEADER_FILL

        for col, d in enumerate(dias, start=2):
            data_str = d.isoformat()
            plantao = _plantao_tecnico_na_data(tec.id, d)
            ausencia = _ausencia_tecnico_na_data(tec.id, d)
            cel = ws_crono.cell(row=linha, column=col)

            if plantao:
                cel.value = plantao.tipo
                cel.fill = COLOR_P1 if plantao.tipo == "P1" else COLOR_P2
                cel.font = Font(color="FFFFFF", bold=True)
            elif ausencia:
                cel.value = "F"
                cel.fill = (
                    COLOR_FERIAS if ausencia.tipo == "ferias" else COLOR_FOLGA
                )
                cel.font = Font(color="FFFFFF")
            elif data_str in feriados:
                cel.value = ""
                cel.fill = COLOR_FERIADO
                cel.font = Font(color="92400e")
            else:
                cel.value = ""

            cel.alignment = CENTER_ALIGN
            cel.border = BORDER_THIN
        linha += 1

    for sup in supervisores_ativos:
        ws_crono.cell(row=linha, column=1, value=sup.nome)
        ws_crono.cell(row=linha, column=1).alignment = LEFT_ALIGN
        ws_crono.cell(row=linha, column=1).font = Font(bold=True)
        ws_crono.cell(row=linha, column=1).fill = HEADER_FILL

        for col, d in enumerate(dias, start=2):
            data_str = d.isoformat()
            plantao = _plantao_supervisor_na_data(sup.id, d)
            ausencia = _ausencia_supervisor_na_data(sup.id, d)
            cel = ws_crono.cell(row=linha, column=col)

            if plantao:
                cel.value = "Sup"
                cel.fill = COLOR_SUP
                cel.font = Font(color="FFFFFF", bold=True)
            elif ausencia:
                cel.value = "F"
                cel.fill = (
                    COLOR_FERIAS if ausencia.tipo == "ferias" else COLOR_FOLGA
                )
                cel.font = Font(color="FFFFFF")
            elif data_str in feriados and not plantao and not ausencia:
                cel.value = ""
                cel.fill = COLOR_FERIADO
                cel.font = Font(color="92400e")
            else:
                cel.value = ""

            cel.alignment = CENTER_ALIGN
            cel.border = BORDER_THIN
        linha += 1

    ajustar_largura_colunas(ws_crono)

    # ---------- Aba Resumo ----------
    ws_resumo = wb.create_sheet("Resumo")
    ws_resumo.append(
        [
            "Nome",
            "Cargo",
            "Plantões P1",
            "Plantões P2",
            "Plantões Supervisor",
            "Dias Ausência",
            "Motivos",
        ]
    )

    aplicar_estilo_cabecalho(ws_resumo)

    for tec in tecnicos_ativos:
        p1 = p2 = 0
        dias_ausencia = 0
        motivos = set()
        for d in dias:
            plantao = _plantao_tecnico_na_data(tec.id, d)
            if plantao:
                if plantao.tipo == "P1":
                    p1 += 1
                else:
                    p2 += 1
            aus = _ausencia_tecnico_na_data(tec.id, d)
            if aus:
                dias_ausencia += 1
                motivos.add(_formatar_motivo(aus.tipo, aus.motivo))
        ws_resumo.append(
            [
                tec.nome,
                "Técnico",
                p1,
                p2,
                0,
                dias_ausencia,
                ", ".join(motivos) if motivos else "-",
            ]
        )

    for sup in supervisores_ativos:
        plantoes_sup = 0
        dias_ausencia = 0
        motivos = set()

        plantoes_sup_query = PlantaoSupervisor.query.filter(
            PlantaoSupervisor.supervisor_id == sup.id,
            PlantaoSupervisor.data_inicio <= max(dias),
            PlantaoSupervisor.data_fim >= min(dias),
        ).all()
        for ps in plantoes_sup_query:
            overlap_inicio = max(ps.data_inicio, min(dias))
            overlap_fim = min(ps.data_fim, max(dias))
            if overlap_inicio <= overlap_fim:
                dias_plantao = (overlap_fim - overlap_inicio).days
                plantoes_sup += dias_plantao

        for d in dias:
            aus = _ausencia_supervisor_na_data(sup.id, d)
            if aus:
                dias_ausencia += 1
                motivos.add(_formatar_motivo(aus.tipo, aus.motivo))
        ws_resumo.append(
            [
                sup.nome,
                "Supervisor",
                0,
                0,
                plantoes_sup,
                dias_ausencia,
                ", ".join(motivos) if motivos else "-",
            ]
        )

    # Ajustar largura das colunas
    ajustar_largura_colunas(ws_resumo)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def gerar_xlsx_tecnicos(mes_str, tecnico_ids):
    """Gera XLSX com detalhamento diário dos técnicos selecionados, agrupando férias em intervalos."""
    _, _, dias = _datas_no_periodo(mes_str)
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório Técnicos"
    ws.append(["Data", "Técnico", "Equipe", "Tipo", "Motivo", "Observação"])
    aplicar_estilo_cabecalho(ws)

    for tec_id in tecnico_ids:
        tecnico = Tecnico.query.get(tec_id)
        if not tecnico or not tecnico.ativo:
            continue
        equipe = (
            Equipe.query.get(tecnico.equipe_id) if tecnico.equipe_id else None
        )
        eq_nome = f"Equipe {equipe.numero}" if equipe else "Sem equipe"

        for d in dias:
            plantao = _plantao_tecnico_na_data(tec_id, d)

            if plantao:
                row = [
                    d.isoformat(),
                    tecnico.nome,
                    eq_nome,
                    plantao.tipo,
                    "Escalado",
                    f"Plantão {plantao.tipo}",
                ]

                ws.append(row)
                last_row = ws.max_row
                tipo_cel = ws.cell(row=last_row, column=4)
                tipo_cel.fill = COLOR_P1 if plantao.tipo == "P1" else COLOR_P2
                tipo_cel.font = Font(color="FFFFFF", bold=True)
                for col in range(1, 7):
                    ws.cell(row=last_row, column=col).alignment = CENTER_ALIGN
                    ws.cell(row=last_row, column=col).border = BORDER_THIN

        periodos = _agrupar_ausencias(tec_id, dias, is_tecnico=True)
        for inicio, fim, tipo, motivo in periodos:
            range_inicio = max(inicio, min(dias))
            range_fim = min(fim, max(dias))
            if range_inicio > range_fim:
                continue
            data_str = f"{_format_date_br(range_inicio)} a {_format_date_br(range_fim)}"
            tipo_str = "Férias" if tipo == "ferias" else "Folga"
            motivo_str = motivo if motivo else "-"
            obs = f"Ausência de {_format_date_br(inicio)} a {_format_date_br(fim)}"
            row = [data_str, tecnico.nome, eq_nome, tipo_str, motivo_str, obs]
            ws.append(row)
            last_row = ws.max_row
            tipo_cel = ws.cell(row=last_row, column=4)
            tipo_cel.fill = COLOR_FERIAS if tipo == "ferias" else COLOR_FOLGA
            tipo_cel.font = Font(color="FFFFFF", bold=True)

            for col in range(1, 7):
                ws.cell(row=last_row, column=col).alignment = CENTER_ALIGN
                ws.cell(row=last_row, column=col).border = BORDER_THIN

    ajustar_largura_colunas(ws)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def gerar_xlsx_supervisores(mes_str, supervisor_ids):
    """Gera XLSX com detalhamento diário dos supervisores selecionados."""
    _, _, dias = _datas_no_periodo(mes_str)
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório Supervisores"
    ws.append(["Data", "Supervisor", "Tipo", "Motivo", "Observação"])
    aplicar_estilo_cabecalho(ws)

    for sup_id in supervisor_ids:
        supervisor = Supervisor.query.get(sup_id)
        if not supervisor or not supervisor.ativo:
            continue

        for d in dias:
            plantao = _plantao_supervisor_na_data(sup_id, d)

            if plantao:
                row = [
                    d.isoformat(),
                    supervisor.nome,
                    "Plantão Supervisor",
                    "Escalado",
                    f"Plantão de {_format_date_br(plantao.data_inicio)} a {_format_date_br(plantao.data_fim)}",
                ]

                ws.append(row)
                last_row = ws.max_row
                tipo_cel = ws.cell(row=last_row, column=3)
                tipo_cel.fill = COLOR_SUP
                tipo_cel.font = Font(color="FFFFFF", bold=True)
                for col in range(1, 6):
                    ws.cell(row=last_row, column=col).alignment = CENTER_ALIGN
                    ws.cell(row=last_row, column=col).border = BORDER_THIN

        periodos = _agrupar_ausencias(sup_id, dias, is_tecnico=False)
        for inicio, fim, tipo, motivo in periodos:
            range_inicio = max(inicio, min(dias))
            range_fim = min(fim, max(dias))
            if range_inicio > range_fim:
                continue
            data_str = f"{_format_date_br(range_inicio)} a {_format_date_br(range_fim)}"
            tipo_str = "Férias" if tipo == "ferias" else "Folga"
            motivo_str = motivo if motivo else "-"
            obs = f"Ausência de {_format_date_br(inicio)} a {_format_date_br(fim)}"
            row = [data_str, supervisor.nome, tipo_str, motivo_str, obs]
            ws.append(row)
            last_row = ws.max_row
            tipo_cel = ws.cell(row=last_row, column=3)
            tipo_cel.fill = COLOR_FERIAS if tipo == "ferias" else COLOR_FOLGA
            tipo_cel.font = Font(color="FFFFFF", bold=True)

            for col in range(1, 6):
                ws.cell(row=last_row, column=col).alignment = CENTER_ALIGN
                ws.cell(row=last_row, column=col).border = BORDER_THIN

    ajustar_largura_colunas(ws)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


# ==================================================


@relatorio_bp.route("/xlsx_geral", methods=["POST"])
def exportar_xlsx_geral():
    """Gera relatório geral (todos os técnicos e supervisores) para o mês selecionado."""
    data = request.get_json()
    mes = data.get("mes")
    if not mes:
        return jsonify({"error": "Mês é obrigatório"}), 400
    try:
        buffer = gerar_xlsx_geral(mes)
        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"Relatorio_Geral_{mes}.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@relatorio_bp.route("/xlsx_tecnicos", methods=["POST"])
def exportar_xlsx_tecnicos():
    """Gera relatório detalhado para técnicos selecionados."""
    data = request.get_json()
    mes = data.get("mes")
    tecnico_ids = data.get("tecnicos_ids", [])
    if not mes or not tecnico_ids:
        return (
            jsonify({"error": "Mês e IDs de técnicos são obrigatórios"}),
            400,
        )
    try:
        buffer = gerar_xlsx_tecnicos(mes, tecnico_ids)
        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"Relatorio_Tecnicos_{mes}.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@relatorio_bp.route("/xlsx_supervisores", methods=["POST"])
def exportar_xlsx_supervisores():
    """Gera relatório detalhado para supervisores selecionados."""
    data = request.get_json()
    mes = data.get("mes")
    supervisor_ids = data.get("supervisores_ids", [])
    if not mes or not supervisor_ids:
        return (
            jsonify({"error": "Mês e IDs de supervisores são obrigatórios"}),
            400,
        )
    try:
        buffer = gerar_xlsx_supervisores(mes, supervisor_ids)
        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"Relatorio_Supervisores_{mes}.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500
