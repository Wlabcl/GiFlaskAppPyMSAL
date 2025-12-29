# run.ps1

param(
    [string]$PythonExe = "python"
)

Write-Host ">>> Проверка виртуального окружения..."

if (-Not (Test-Path ".\.venv")) {
    Write-Host ">>> Создаю новое venv..."
    & $PythonExe -m venv .venv
}

$VenvPython = ".\.venv\Scripts\python.exe"

Write-Host ">>> Активирую venv..."
. .\.venv\Scripts\Activate.ps1

if (Test-Path ".\requirements.txt") {
    Write-Host ">>> Проверяю зависимости..."

    $reqFile = ".\requirements.txt"
    $freezeFile = ".\.venv\_installed.txt"

    # Обновляем pip
    & $VenvPython -m pip install --upgrade pip

    # Генерируем список установленных пакетов
    & $VenvPython -m pip freeze > $freezeFile 2>$null

    $needInstall = $false

    if (-Not (Test-Path $freezeFile)) {
        Write-Host ">>> Список установленных пакетов не найден. Устанавливаю всё из requirements.txt..."
        $needInstall = $true
    } elseif ((Get-Content $freezeFile | Measure-Object -Line).Lines -eq 0) {
        Write-Host ">>> Список пакетов пуст. Устанавливаю всё из requirements.txt..."
        $needInstall = $true
    } else {
        $diff = Compare-Object (Get-Content $reqFile) (Get-Content $freezeFile)
        if ($diff) {
            Write-Host ">>> Обнаружены различия. Устанавливаю отсутствующие зависимости..."
            $needInstall = $true
        } else {
            Write-Host ">>> Все зависимости актуальны."
        }
    }

    if ($needInstall) {
        & $VenvPython -m pip install -r $reqFile
    }

    Remove-Item $freezeFile -Force -ErrorAction SilentlyContinue
}

if (Test-Path ".\src\run.py") {
    Write-Host ">>> Запускаю run.py..."
    & $VenvPython .\src\run.py
    # & $VenvPython .\src\test.py
} else {
    Write-Host ">>> Файл run.py не найден. Проверяю версию Python..."
    & $VenvPython --version
    
    if ($env:VIRTUAL_ENV) {
        Write-Host ">>> Деактивирую venv..."
        deactivate
    }
}
