# Abre Caster Hub en su propia ventana servido desde http://localhost, para que Windows muestre
# el icono del campeonato en la barra de título y en la barra de tareas (con file:// el navegador
# siempre pone el globo genérico). El servidor solo escucha en este PC y se apaga al cerrar la ventana.
# Lo lanza "lanzar.vbs" (sin ventana de consola); lo instala tools\instalar.ps1.
param([string]$Dir = $PSScriptRoot, [int]$Port = 47826)
$ErrorActionPreference = "Stop"
$url = "http://localhost:$Port/"

# Firefox primero; si no está, Edge o Chrome en modo aplicación
$navegador = @(
    "$env:ProgramFiles\Mozilla Firefox\firefox.exe",
    "${env:ProgramFiles(x86)}\Mozilla Firefox\firefox.exe",
    "$env:LOCALAPPDATA\Mozilla Firefox\firefox.exe",
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe"
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1

if (-not $navegador) { Start-Process (Join-Path $Dir "index.html"); exit }   # sin Firefox/Edge/Chrome: abre el archivo tal cual

if ((Split-Path $navegador -Leaf) -eq "firefox.exe") {
    # Firefox no tiene modo aplicación: usa un perfil propio (no toca el Firefox normal) sin pestañas ni barra
    # de direcciones (userChrome.css), con la barra de título normal de Windows
    # (para cerrar/minimizar) y sin pantallas de bienvenida. Alt muestra el menú; F5 recarga.
    $perfil = Join-Path $Dir "perfil-firefox"
    New-Item -ItemType Directory -Force -Path (Join-Path $perfil "chrome") | Out-Null
    filter Out-Utf8($ruta) { [IO.File]::WriteAllText($ruta, $_, (New-Object Text.UTF8Encoding $false)) }   # sin BOM
    @'
user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);
user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("browser.aboutwelcome.enabled", false);
user_pref("browser.startup.homepage_override.mstone", "ignore");
user_pref("startup.homepage_welcome_url", "");
user_pref("startup.homepage_welcome_url.additional", "");
user_pref("browser.startup.firstrunSkipsHomepage", true);
user_pref("datareporting.policy.dataSubmissionPolicyBypassNotification", true);
user_pref("toolkit.telemetry.reportingpolicy.firstRun", false);
user_pref("browser.tabs.inTitlebar", 0);
user_pref("browser.tabs.warnOnClose", false);
user_pref("browser.sessionstore.resume_from_crash", false);
user_pref("browser.translations.automaticallyPopup", false);
user_pref("sidebar.revamp", false);
user_pref("browser.toolbars.bookmarks.visibility", "never");
'@ | Out-Utf8 (Join-Path $perfil "user.js")
    @'
#TabsToolbar, #nav-bar, #PersonalToolbar, #sidebar-main { visibility: collapse !important; }
'@ | Out-Utf8 (Join-Path $perfil "chrome\userChrome.css")
    $abrir = { Start-Process -FilePath $navegador -ArgumentList "-profile", "`"$perfil`"", "-new-window", $url -PassThru }
} else {
    $perfil = Join-Path $Dir "perfil-navegador"
    $abrir = { Start-Process -FilePath $navegador -ArgumentList "--app=$url", "--user-data-dir=`"$perfil`"", "--no-first-run", "--start-maximized" -PassThru }
}

$l = New-Object System.Net.HttpListener
$l.Prefixes.Add($url)
try { $l.Start() } catch { & $abrir | Out-Null; exit }   # ya hay un Hub abierto sirviendo: solo abre otra ventana

$tipos = @{ ".html" = "text/html; charset=utf-8"; ".ico" = "image/x-icon"; ".png" = "image/png"; ".json" = "application/json" }
$raiz = (Resolve-Path $Dir).Path
$proc = & $abrir
$pend = $l.BeginGetContext($null, $null)
try {
    while ($true) {
        if ($pend.AsyncWaitHandle.WaitOne(500)) {
            $ctx = $l.EndGetContext($pend); $pend = $l.BeginGetContext($null, $null)
            $ruta = [Uri]::UnescapeDataString($ctx.Request.Url.AbsolutePath.TrimStart("/"))
            if (-not $ruta) { $ruta = "index.html" }
            $f = [IO.Path]::GetFullPath((Join-Path $raiz $ruta))
            $res = $ctx.Response
            if ($f.StartsWith($raiz) -and (Test-Path $f -PathType Leaf)) {
                $bytes = [IO.File]::ReadAllBytes($f)
                $res.ContentType = $tipos[[IO.Path]::GetExtension($f).ToLower()]
                $res.Headers.Add("Cache-Control", "no-cache")
                $res.ContentLength64 = $bytes.Length; $res.OutputStream.Write($bytes, 0, $bytes.Length)
            } else { $res.StatusCode = 404 }
            $res.Close()
        }
        # La ventana usa su propio perfil, así que el proceso del navegador vive mientras esté abierta.
        if ($proc.HasExited -and -not (Get-CimInstance Win32_Process -Filter "Name='$(Split-Path $navegador -Leaf)'" | Where-Object { $_.CommandLine -like "*$perfil*" })) { break }
    }
} finally { $l.Stop(); $l.Close() }
