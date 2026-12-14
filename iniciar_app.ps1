$ErrorActionPreference = "Stop"

# Diretório do projeto
$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# Python da venv
$PythonExe = Join-Path $ProjectDir "venv\Scripts\python.exe"
$App = Join-Path $ProjectDir "app.py"
$Port = 5000

# Domínio fixo do ngrok
$NgrokDomain = "https://esteemed-emote-filing.ngrok-free.dev"
# $NgrokDomain = "felt-tip-iphone-outbound.ngrok-free.dev"
$NgrokApiUrl = "http://localhost:4040/api/tunnels"
# Tenta encontrar o ngrok de forma mais inteligente
$NgrokExePath = $null

# 1. Caminho antigo (caso ainda exista)
$OldPath = "C:\Users\monit\OneDrive\Desktop\ngrok.exe"
if (Test-Path $OldPath) {
    $NgrokExePath = $OldPath
}

# 2. Procura no PATH
if (-not $NgrokExePath) {
    $NgrokExePath = (Get-Command ngrok -ErrorAction SilentlyContinue).Source
}

# 3. Caminhos comuns
if (-not $NgrokExePath) {
    $PossiblePaths = @(
        "$env:LOCALAPPDATA\ngrok\ngrok.exe",
        "$env:USERPROFILE\Desktop\ngrok.exe",
        "$env:USERPROFILE\Downloads\ngrok.exe",
        "C:\ngrok\ngrok.exe"
    )
    foreach ($path in $PossiblePaths) {
        if (Test-Path $path) {
            $NgrokExePath = $path
            break
        }
    }
}

# Validações Flask
if (-not (Test-Path $PythonExe)) {
    throw "Python da venv não encontrado: $PythonExe"
}

if (-not (Test-Path $App)) {
    throw "Arquivo app.py não encontrado: $App"
}

# -------------------- Flask --------------------
# Verifica se já existe algo ouvindo a porta
$Listening = Get-NetTCPConnection `
    -LocalPort $Port `
    -State Listen `
    -ErrorAction SilentlyContinue

if (-not $Listening) {
    # Inicia a aplicação
    Start-Process `
        -FilePath $PythonExe `
        -ArgumentList "`"$App`"" `
        -WorkingDirectory $ProjectDir `
        -WindowStyle Hidden

    # Aguarda até 15 segundos pela subida da aplicação
    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Seconds 1
        $Listening = Get-NetTCPConnection `
            -LocalPort $Port `
            -State Listen `
            -ErrorAction SilentlyContinue
        if ($Listening) {
            break
        }
    }
    if (-not $Listening) {
        throw "A aplicação não iniciou na porta $Port."
    }
}

# -------------------- ngrok --------------------
# Verifica se o ngrok está disponível no PATH
if (Test-Path $NgrokExePath) {
    $NgrokExe = $NgrokExePath
} else {
    $NgrokExe = (Get-Command ngrok -ErrorAction SilentlyContinue).Source
    if (-not $NgrokExe) {
        Write-Warning "ngrok não encontrado no PATH. O túnel não será iniciado."
        exit 0
    }
}

$NgrokRunning = $false
try {
    $Tunnels = Invoke-RestMethod -Uri $NgrokApiUrl -ErrorAction Stop
    foreach ($tunnel in $Tunnels.tunnels) {
        if ($tunnel.public_url -like "*$NgrokDomain*") {
            $NgrokRunning = $true
            break
        }
    }
} catch {
    # API não acessível -> ngrok não está em execução
    $NgrokRunning = $false
}

if (-not $NgrokRunning) {
    Write-Host "Iniciando ngrok com domínio $NgrokDomain..."
    Start-Process `
        -FilePath $NgrokExe `
        -ArgumentList "http --domain=$NgrokDomain 5000" `
        -WindowStyle Hidden `
        -WorkingDirectory $ProjectDir

    # Pequena pausa para o ngrok iniciar (opcional)
    Start-Sleep -Seconds 3

} else {
    Write-Host "Túnel ngrok já está ativo para $NgrokDomain."
}

exit 0