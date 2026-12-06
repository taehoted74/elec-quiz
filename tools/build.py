"""장쌤 공부방 빌드 도구

사용법 (저장소 맨 위 폴더에서):
    python3 tools/build.py

하는 일
1. data/certs.json 의 각 종목 문제 파일을 검사하고 문항 수(count)를 갱신
2. 아이콘(icon-192/512, apple-touch-icon, PC용 .ico) 생성
3. manifest.webmanifest, sw.js 생성 (오프라인 캐시 목록에 모든 종목 파일 포함)
4. dist/JangStudy.zip 생성: 인터넷 없이 PC에서 쓰는 단일 파일판 + 바탕화면 아이콘 설치 파일
"""
import json, os, zipfile, shutil, hashlib
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
APP = "장쌤 공부방"

# 1. 데이터 검사
certs = json.load(open("data/certs.json", encoding="utf-8"))
bundle = {"certs": certs, "data": {}}
for c in certs:
    qs = json.load(open(c["file"], encoding="utf-8"))
    codes = {s["code"] for s in c["subjects"]}
    ids = set()
    for q in qs:
        assert {"id", "s", "t", "f", "q", "a", "w", "e"} <= q.keys(), q
        assert q["s"] in codes, (c["id"], q["id"], q["s"])
        assert len(q["w"]) in (3, 4) and len(set(q["w"])) == len(q["w"]) and q["a"] not in q["w"], q["id"]
        assert q["f"] in (1, 2, 3) and q["id"] not in ids, q["id"]
        ids.add(q["id"])
    c["count"] = len(qs)
    bundle["data"][c["file"]] = qs
    if c.get("notes"):
        ns = json.load(open(c["notes"], encoding="utf-8"))
        for n in ns:
            assert {"s", "t", "b"} <= n.keys() and n["s"] in codes and n["b"], (c["id"], n.get("t"))
        bundle["data"][c["notes"]] = ns
        print(f'  이론 카드 {len(ns)}장')
    print(f'{c["name"]} {c.get("stage","")}: {len(qs)}문항')
open("data/certs.json", "w", encoding="utf-8").write(json.dumps(certs, ensure_ascii=False, indent=1) + "\n")

# 2. 아이콘: 파란 바탕 + 펼친 책 + 노란 번개 책갈피 + KEC 전선 색 띠
S = 512
im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
d.rounded_rectangle([0, 0, S - 1, S - 1], radius=104, fill=(31, 95, 191, 255))
d.polygon([(96, 150), (250, 178), (250, 372), (96, 344)], fill=(255, 255, 255))
d.polygon([(262, 178), (416, 150), (416, 344), (262, 372)], fill=(236, 241, 250))
d.polygon([(96, 344), (250, 372), (262, 372), (416, 344), (416, 360), (262, 388), (250, 388), (96, 360)], fill=(200, 214, 238))
for y in (214, 250, 286):
    d.line([(122, y), (226, y + 5)], fill=(31, 95, 191), width=8)
d.polygon([(330, 120), (296, 214), (322, 214), (304, 290), (366, 190), (338, 190), (360, 120)], fill=(255, 214, 0))
cols = [(139, 74, 38), (26, 26, 26), (141, 146, 151), (255, 255, 255)]
w = S / 5
for i, col in enumerate(cols):
    d.rectangle([i * w, 430, (i + 1) * w, 470], fill=col)
d.rectangle([4 * w, 430, S, 470], fill=(47, 154, 62))
for k in range(6):
    x0 = 4 * w + k * 20
    d.polygon([(x0, 470), (x0 + 10, 470), (x0 + 30, 430), (x0 + 20, 430)], fill=(242, 207, 29))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=104, fill=255)
im.putalpha(mask)
im.resize((512, 512)).save("icon-512.png")
im.resize((192, 192), Image.LANCZOS).save("icon-192.png")
flat = Image.new("RGBA", (S, S), (31, 95, 191, 255)); flat.alpha_composite(im)
flat.convert("RGB").resize((180, 180), Image.LANCZOS).save("apple-touch-icon.png")

# 3. manifest, service worker
man = {"name": APP, "short_name": APP, "start_url": "./", "scope": "./", "display": "standalone",
       "background_color": "#ffffff", "theme_color": "#1f5fbf", "lang": "ko",
       "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
                 {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"},
                 {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}
open("manifest.webmanifest", "w", encoding="utf-8").write(json.dumps(man, ensure_ascii=False, indent=1))
files = ["./", "index.html", "guide.html", "manifest.webmanifest", "icon-192.png", "icon-512.png",
         "apple-touch-icon.png", "data/certs.json"] + [c["file"] for c in certs] + [c["notes"] for c in certs if c.get("notes")]
ver = hashlib.sha1((json.dumps(bundle, ensure_ascii=False) + open("index.html", encoding="utf-8").read()).encode()).hexdigest()[:10]
sw = f"""const C='jangstudy-{ver}',F={json.dumps(files)};
self.addEventListener('install',e=>{{e.waitUntil(caches.open(C).then(c=>c.addAll(F)).then(()=>self.skipWaiting()))}});
self.addEventListener('activate',e=>{{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))}});
self.addEventListener('fetch',e=>{{if(e.request.method!=='GET')return;
 e.respondWith(fetch(e.request).then(r=>{{if(r.ok){{const cp=r.clone();caches.open(C).then(c=>c.put(e.request,cp))}}return r}}).catch(()=>caches.match(e.request,{{ignoreSearch:true}}).then(r=>r||caches.match('index.html'))))}});
"""
open("sw.js", "w").write(sw)

# 4. PC 오프라인판
out = "dist/JangStudy"
shutil.rmtree("dist", ignore_errors=True); os.makedirs(out)
html = open("index.html", encoding="utf-8").read()
data = json.dumps(bundle, ensure_ascii=False).replace("</", "<\\/")
html = html.replace("<script>\n{", '<script id="bundle" type="application/json">' + data + "</script>\n<script>\n{", 1)
open(f"{out}/JangStudy.html", "w", encoding="utf-8").write(html)
shutil.copy("guide.html", f"{out}/guide.html")
for f in ("icon-192.png",):
    shutil.copy(f, f"{out}/{f}")
im.save(f"{out}/JangStudy.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

ps = r"""# 장쌤 공부방 - 바탕화면 바로가기 설치
$ErrorActionPreference = 'Stop'
try {
  $src  = Split-Path -Parent $MyInvocation.MyCommand.Path
  $dest = Join-Path $env:LOCALAPPDATA 'JangStudy'
  New-Item -ItemType Directory -Force -Path $dest | Out-Null
  foreach ($f in 'JangStudy.html','JangStudy.ico','guide.html','icon-192.png') {
    Copy-Item -Force (Join-Path $src $f) (Join-Path $dest $f)
  }
  $desktop = [Environment]::GetFolderPath('Desktop')
  # 예전 이름(전기기능사 문제은행) 바로가기 정리
  Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $desktop '전기기능사 문제은행.lnk')
  Remove-Item -Recurse -Force -ErrorAction SilentlyContinue (Join-Path $env:LOCALAPPDATA 'ElecQuiz')

  $html = Join-Path $dest 'JangStudy.html'
  $url  = ([System.Uri]$html).AbsoluteUri
  $cands = @(
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
  )
  $browser = $cands | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
  $ws  = New-Object -ComObject WScript.Shell
  $lnk = $ws.CreateShortcut((Join-Path $desktop '장쌤 공부방.lnk'))
  if ($browser) { $lnk.TargetPath = $browser; $lnk.Arguments = "--app=`"$url`"" } else { $lnk.TargetPath = $html }
  $lnk.WorkingDirectory = $dest
  $lnk.IconLocation     = (Join-Path $dest 'JangStudy.ico') + ',0'
  $lnk.Description      = '장쌤 공부방 (오프라인)'
  $lnk.Save()
  Write-Host ''
  Write-Host '설치가 끝났습니다.' -ForegroundColor Green
  Write-Host '바탕화면의 [장쌤 공부방] 아이콘을 더블클릭하세요.'
  if ($browser) { Write-Host ('실행 브라우저: ' + $browser) } else { Write-Host '크롬/엣지를 찾지 못해 기본 브라우저로 엽니다.' -ForegroundColor Yellow }
  Write-Host '이제 내려받은 압축 파일과 폴더는 지워도 됩니다.'
} catch {
  Write-Host ('설치 중 오류가 났습니다: ' + $_.Exception.Message) -ForegroundColor Red
  Write-Host 'JangStudy.html 파일을 더블클릭해서 직접 열어도 똑같이 쓸 수 있습니다.'
}
"""
un = r"""# 장쌤 공부방 - 제거
$desktop = [Environment]::GetFolderPath('Desktop')
Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $desktop '장쌤 공부방.lnk')
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue (Join-Path $env:LOCALAPPDATA 'JangStudy')
Write-Host '바로가기와 프로그램 파일을 지웠습니다. (풀이 기록은 크롬 안에 남아 있을 수 있습니다)' -ForegroundColor Green
"""
open(f"{out}/setup.ps1", "w", encoding="utf-8-sig", newline="\r\n").write(ps)
open(f"{out}/uninstall.ps1", "w", encoding="utf-8-sig", newline="\r\n").write(un)
for name, script in (("Install.bat", "setup.ps1"), ("Uninstall.bat", "uninstall.ps1")):
    open(f"{out}/{name}", "w", encoding="ascii", newline="").write(
        f'@echo off\r\npowershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0{script}"\r\necho.\r\npause\r\n')
readme = """장쌤 공부방 (오프라인판)
==========================

[윈도우 PC에 설치하기]
1. JangStudy.zip을 마우스 오른쪽 버튼으로 누르고 [압축 풀기]를 고릅니다.
2. 압축을 푼 폴더에서 Install.bat을 더블클릭합니다.
   - "Windows의 PC 보호" 창이 뜨면 [추가 정보] → [실행]을 누릅니다.
3. 바탕화면의 [장쌤 공부방] 아이콘을 더블클릭하면 크롬 창으로 열립니다.

[설치 없이 쓰기]
JangStudy.html을 더블클릭해도 똑같이 쓸 수 있습니다.

[휴대폰]
https://taehoted74.github.io/elec-quiz/ 를 열고 홈 화면에 추가하세요.

[자세한 안내] guide.html
[지우기] Uninstall.bat
"""
open(f"{out}/README.txt", "w", encoding="utf-8-sig", newline="\r\n").write(readme)
with zipfile.ZipFile("dist/JangStudy.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(out)):
        z.write(f"{out}/{f}", f"JangStudy/{f}")
print("dist/JangStudy.zip", os.path.getsize("dist/JangStudy.zip"), "bytes")
