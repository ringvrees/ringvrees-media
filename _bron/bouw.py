#!/usr/bin/env python3
"""Bouwt ringvrees.nl uit _bron/artikelen/*.json.

Gebruik (vanuit de root van de gh-pages-branch):  python3 _bron/bouw.py

Elk artikel is één JSON-bestand in _bron/artikelen/ met deze velden:
  slug        url-deel, kleine letters en streepjes (bv. "2026-11-22-poppers-wallen")
  datum       "YYYY-MM-DD"
  tijd        optioneel "HH:MM" (volgorde op dezelfde dag; standaard 17:00)
  type        "nieuws" of "tijdloos"
  rubriek     kort label, bv. "Wallen", "Verkeer", "Cultuur"
  titel       de kop (satirisch, met Amsterdam/onderwerp erin)
  lede        1 à 2 zinnen intro
  beeld       pad naar header-afbeelding 1600x900 (bv. "/img/artikelen/<slug>.jpg"), zonder slide-info
  beeld_alt   korte feitelijke omschrijving van het beeld
  beeld_bron  bij een foto verplicht en beginnend met "Foto:" (dan toont de site hem in kaartjes als zwevende afdruk);
              bij een getekende graphic weglaten. Noem de fotograaf en licentie (bv. "Foto: Naam via Unsplash")
  blokken     lijst van blokken, elk één van:
                {"p": "alinea"}                     (mag <b>, <i>, <a> bevatten)
                {"tussenkop": "tekst"}
                {"citaat": "tekst", "door": "L.B. (34), Lauriergracht"}
                {"getal": "388", "tekst": "uur zaten ..."}
                {"lijst": ["item", ...], "vinkjes": true/false}
                {"tabel": {"kop": ["", "GTA VI", "Amsterdam"], "rijen": [["Bouwtijd","8 jaar","15 jaar"], ...]}}
                {"beeld": "/img/artikelen/x.jpg", "alt": "..."}   (knipselbeeld: /img/artikelen/g/<slug>-1.webp, gemaakt met
                                                    tools/artikelgraphic.py in de werkplaats)
  doorstuur   de doorstuur-regel uit de caption (bv. "Stuur door naar ...")
  seo_titel   optioneel, eigen <title> voor Google (max ~60 tekens); anders "<titel> | Ringvrees"
  seo_beschrijving optioneel, eigen meta description (max ~155 tekens); anders de lede
  Interview (fictief, anoniem, als lopende tekst):
              {"interview": {"wie": "L.B. (34)", "waar": "Lauriergracht"}} als kopje,
              daarna gewone p- en tussenkop-blokken met de quotes erdoorheen geweven
  bron        alleen bij eigen onderzoek of exclusief nieuws van één medium (zoals "Via @..." in de caption):
              naam van het medium, bv. "AT5". Toont onderaan "Bron: AT5". Bij algemeen nieuws weglaten.
  bron_url    optioneel, link naar het bronartikel
  bronnen     optioneel, lijst [{"naam": "menukaarten via menunu.nl", "url": "https://menunu.nl/amsterdam/koffie"}]:
              één kleine regel "Bronnen: ..." onderaan het artikel. Voor Telbureau-data: noem de bron HIER,
              niet droog in de tekst of in de eenheid (eigenaar, 10 dec: de grap van de thermosfles blijft heel).
  ingepland   optioneel true: het artikel staat klaar maar is nog NIET zichtbaar (geen pagina, niet op de
              homepagina, niet in sitemap of feed). De ronde van datum+tijd haalt het veld weg en bouwt.
              Zie tools/regie.md in de werkplaats.
  bijgewerkt  optioneel "YYYY-MM-DD": bij tijdloze artikelen de datum van de laatste inhoudelijke update
              (de site toont dan "Bijgewerkt op ..."; zonder dit veld geldt de datum)
  instagram   optioneel, url van de Instagram-post
"""
import json, html, pathlib, datetime, re, unicodedata, hashlib
from zoneinfo import ZoneInfo
import sys as _sys
_sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import deel as DEEL

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://ringvrees.nl"
MAANDEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus",
           "september", "oktober", "november", "december"]
DAGEN = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"]
IG = "https://www.instagram.com/ringvrees/"
FB = "https://www.facebook.com/Ringvrees"
ORG = {"@type": "NewsMediaOrganization", "publishingPrinciples": "https://ringvrees.nl/over/#werkwijze", "correctionsPolicy": "https://ringvrees.nl/over/#contact", "masthead": "https://ringvrees.nl/over/#redactie", "name": "Ringvrees", "alternateName": ["@ringvrees", "Ringvrees.nl"],
       "url": "https://ringvrees.nl/", "logo": {"@type": "ImageObject", "url": "https://ringvrees.nl/icon-512.png", "width": 512, "height": 512},
       "description": "Satirisch nieuwsplatform uit Amsterdam. Dagelijks echt Amsterdams nieuws, maar dan zoals het écht voelt binnen de A10.",
       "email": "hallo@ringvrees.nl", "areaServed": "Amsterdam", "sameAs": [IG, FB]}


def nl_datum(d, dag=False):
    s = f"{d.day} {MAANDEN[d.month - 1]}"
    return (DAGEN[d.weekday()].capitalize() + " " + s) if dag else s


def rslug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def rubriek_url(r):
    if r == "Telbureau":
        return "/telbureau/"
    return f"/rubriek/{rslug(r)}/"


def esc(s):
    return html.escape(s, quote=True)


def kop(titel, beschrijving, url, beeld=None, extra="", deel=None):
    if deel:
        img = f'\n<meta property="og:image" content="{SITE}{deel}">\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n<meta property="og:image:type" content="image/jpeg">'
    else:
        img = f'\n<meta property="og:image" content="{SITE}{beeld}">\n<meta property="og:image:width" content="1600">\n<meta property="og:image:height" content="900">\n<meta property="og:image:type" content="image/jpeg">' if beeld else f'\n<meta property="og:image" content="{SITE}/img/deel/ringvrees.jpg">\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n<meta property="og:image:type" content="image/jpeg">'
    beschrijving = kort(beschrijving)
    return f"""<!DOCTYPE html>
<html lang="nl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(titel)}</title>
<meta name="description" content="{esc(beschrijving)}">
<link rel="canonical" href="{SITE}{url}">
<meta property="og:title" content="{esc(titel)}">
<meta property="og:description" content="{esc(beschrijving)}">
<meta property="og:site_name" content="Ringvrees">
<meta property="og:type" content="{'article' if url.startswith('/nieuws/') else 'website'}">
<meta property="og:locale" content="nl_NL">
<meta name="twitter:card" content="summary_large_image">
<meta property="og:url" content="{SITE}{url}">{img}
<meta name="theme-color" content="#111012">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/manifest.webmanifest">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Ringvrees">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
<meta name="robots" content="max-image-preview:large">
<link rel="preload" href="/fonts/inter-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/dm-serif-display-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/style.css?v={CSS_V}">
<link rel="alternate" type="application/rss+xml" title="Ringvrees" href="/feed.xml">{extra}
</head>
<body>"""


def balk(vandaag, home=False):
    logo = '<a class="logo" href="/">RINGVREES</a>'
    if home:
        logo = '<h1 style="margin:0;font-size:inherit;font-weight:inherit;line-height:inherit">' + logo + '</h1>'
    return f"""<div class="strip"><div class="wrap"><span>{nl_datum(vandaag, True)}{STRIPWEER if home else ""}</span><span><button class="sat-knop" type="button" onclick="document.getElementById('verklaring').showModal()"><b>Satire</b></button> · Nieuws van binnen de A10</span></div></div>
<dialog id="verklaring" class="verklaring" onclick="if(event.target===this)this.close()"><div class="vk-in">
  <div class="vk-stempel">Officiële verklaring</div>
  <p class="vk-kop">Alles op Ringvrees is satire.*</p>
  <p class="vk-ster">* Behalve voor wie binnen de A10 woont. Die leest het gewoon als nieuws.</p>
  <p class="vk-uit">Of het voor jou satire is, hangt dus af van je postcode.</p>
  <div class="vk-knoppen"><button type="button" class="vk-ok" onclick="this.closest('.vk-in').classList.add('stap2')">Begrepen</button><a class="vk-check" href="/afstand/">Ik woon buiten de ring →</a></div>
  <div class="vk-voet">Ringvrees · Afdeling Juridische Zaken Binnen de Ring</div>
  <div class="vk-twee">
    <p class="vk-kop">Bedankt voor uw begrip.</p>
    <p class="vk-ster">U ontvangt binnen 6 tot 8 weken een schriftelijke bevestiging. Per bakfiets.</p>
    <p class="vk-uit">Woont u buiten de ring? Dan kan het iets langer duren.</p>
    <div class="vk-afgehandeld">Afgehandeld</div>
    <button type="button" class="vk-ok" onclick="if(location.pathname==='/'){{var d=this.closest('dialog');d.close();d.querySelector('.vk-in').classList.remove('stap2')}}else{{location.href='/'}}">Terug naar het nieuws</button>
  </div>
</div></dialog>
<header class="top"><div class="wrap">
  {logo}
  <nav class="nav"><a class="hide" href="/#nieuws">Nieuws</a><a class="hide" href="/#handboek">Handboek</a><a class="hide" href="/telbureau/">Telbureau</a><a class="hide" href="/rubrieken/">Rubrieken</a><a class="hide" href="/over/">Over</a><a class="ig" href="/test/#vragen">Doe de test →</a>
  <details class="menu"><summary aria-label="Menu"><span></span><span></span><span></span></summary>
   <div class="menu-paneel" onclick="this.parentNode.removeAttribute('open')"><a href="/#nieuws">Nieuws</a><a href="/#handboek">Handboek</a><a href="/telbureau/">Het Telbureau</a><a href="/rubrieken/">Rubrieken</a><a href="/over/">Over Ringvrees</a><a href="/test/#vragen">Heb jij ringvrees? De test</a><a href="/afstand/">Ringcheck</a><a href="{IG}">Instagram</a><a href="{FB}">Facebook</a><a class="app-knop" href="#app" onclick="event.preventDefault();ringvreesApp()">Ringvrees als app</a><a class="meld-knop" href="#meldingen" hidden onclick="event.preventDefault();ringvreesMeld()">Meldingen aan</a></div>
  </details></nav>
</div></header>"""


VOET = """<footer><div class="wrap"><div class="rc-voet"><button class="rc-knop" type="button" onclick="ringcheck()">📍 Ringcheck: sta ik binnen de A10?</button></div><span>Ringvrees is satire. Alles is gebaseerd op echt nieuws, maar dan zoals het écht voelt binnen de A10.</span></div></footer>
<script>(function(){
/* Paaseitje: typ ergens op de site "A10" en de pagina rijdt een rondje over de ring. */
var b="";
document.addEventListener("keydown",function(e){
 var t=e.target;
 if(e.metaKey||e.ctrlKey||e.altKey||(t&&(t.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))))return;
 b=(b+(e.key&&e.key.length===1?e.key:"")).toLowerCase().slice(-3);
 if(b==="a10"){b="";rond();}
});
function rond(){
 var h=document.documentElement;
 if(h.classList.contains("rond")||document.querySelector(".ring-melding"))return;
 var stil=window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches;
 if(!stil){document.body.style.transformOrigin="50% "+(window.scrollY+window.innerHeight/2)+"px";h.classList.add("rond");setTimeout(function(){h.classList.remove("rond");document.body.style.transformOrigin="";},1600);}
 setTimeout(melding,stil?0:1500);
}
function melding(){
 var d=document.createElement("div");d.className="ring-melding";d.setAttribute("role","status");
 d.innerHTML='<span class="ring-stempel">Rondje A10</span><b>U heeft de hele ring rondgereden.</b><span>32 kilometer, nul keer de afslag gemist. Gefeliciteerd: u bent nu officieel Amsterdammer.</span>';
 d.onclick=function(){d.remove()};
 document.body.appendChild(d);
 setTimeout(function(){d.classList.add("weg")},5200);setTimeout(function(){d.remove()},5800);
}
})();</script>
<dialog id="app" class="verklaring" onclick="if(event.target===this)this.close()"><div class="vk-in">
  <div class="vk-stempel">Aanvraag</div>
  <p class="vk-kop">Ringvrees op je beginscherm</p>
  <p class="vk-ster app-ios" hidden>Tik op het deelicoon (het vierkantje met de pijl omhoog) en kies <b>Zet op beginscherm</b>.</p>
  <p class="vk-ster app-rest" hidden>Open het menu van je browser en kies <b>App installeren</b> of <b>Toevoegen aan startscherm</b>.</p>
  <p class="vk-uit">Daarna open je Ringvrees met één tik, zonder adresbalk. Scheelt een omweg. En omwegen eindigen nog weleens buiten de ring. Op je telefoon kun je in de app ook meldingen aanzetten voor groot nieuws.</p>
  <div class="vk-knoppen"><button type="button" class="vk-ok app-nu" hidden>Installeer de app</button><button type="button" class="vk-ok" style="background:transparent;color:var(--ink);border:2px solid var(--ink)" onclick="this.closest('dialog').close()">Sluiten</button></div>
  <div class="vk-voet">Ringvrees · Afdeling Digitale Zaken Binnen de Ring</div>
</div></dialog>
<script>(function(){
/* Web-app: service worker, installeren en verversen. Geen cookies, geen pushmeldingen (nog niet). */
var los=(window.matchMedia&&matchMedia("(display-mode: standalone)").matches)||navigator.standalone===true,vraag=null,d=document.getElementById("app");
if(los){document.documentElement.classList.add("als-app");[].forEach.call(document.querySelectorAll(".app-knop"),function(a){a.remove()});}
addEventListener("beforeinstallprompt",function(e){e.preventDefault();vraag=e;});
addEventListener("appinstalled",function(){vraag=null;if(d.open)d.close();});
window.ringvreesApp=function(){
 var ios=/iPhone|iPad|iPod/.test(navigator.userAgent)||(navigator.platform==="MacIntel"&&navigator.maxTouchPoints>1);
 d.querySelector(".app-ios").hidden=!ios;d.querySelector(".app-rest").hidden=ios||!!vraag;d.querySelector(".app-nu").hidden=!vraag;d.showModal();
};
d.querySelector(".app-nu").onclick=function(){if(!vraag)return;vraag.prompt();vraag.userChoice.then(function(){vraag=null;d.close();});};
if("serviceWorker" in navigator)addEventListener("load",function(){navigator.serviceWorker.register("/sw.js").catch(function(){});});
/* Een app ververst niet vanzelf: wie na een kwartier terugkomt krijgt de nieuwste versie. */
if(los){var weg=0;document.addEventListener("visibilitychange",function(){if(document.hidden)weg=Date.now();else if(weg&&Date.now()-weg>(location.pathname.indexOf("/nieuws/")===0?9e5:6e4))location.reload();});}
})();</script>
<dialog id="meld" class="verklaring" onclick="if(event.target===this)this.close()"><div class="vk-in">
  <div class="vk-stempel">Meldingen</div>
  <p class="vk-kop meld-kop">Meldingen staan aan</p>
  <p class="vk-ster meld-tekst">Je krijgt een seintje als er groot nieuws is van binnen de ring. Niet vaker dan nodig.</p>
  <p class="vk-uit meld-uit">Liever niet meer? Zet ze hier uit. Je kunt ze altijd weer aanzetten via het menu.</p>
  <div class="vk-knoppen"><button type="button" class="vk-ok meld-actie">Meldingen uit</button><button type="button" class="vk-ok meld-nee" style="background:transparent;color:var(--ink);border:2px solid var(--ink)" onclick="this.closest('dialog').close()">Sluiten</button></div>
  <div class="vk-voet">Ringvrees · Afdeling Seintjes Binnen de Ring</div>
</div></dialog>
<script>(function(){
/* Pushmeldingen via OneSignal: ALLEEN in de geïnstalleerde app op een telefoon. In de browser en op de computer laadt OneSignal nooit.
   Toestemming wordt pas gevraagd als iemand zelf op "Meldingen aan" tikt (auto-prompt staat uit in OneSignal). */
var los=(window.matchMedia&&matchMedia("(display-mode: standalone)").matches)||navigator.standalone===true;
var tel=/Android|iPhone|iPad|iPod/i.test(navigator.userAgent)||(navigator.platform==="MacIntel"&&navigator.maxTouchPoints>1);
if(!los||!tel||!("serviceWorker" in navigator))return;
var OS=null,d=document.getElementById("meld"),k=document.querySelector(".meld-knop");
function aan(){return !!(OS&&OS.Notifications.permission&&OS.User.PushSubscription.optedIn);}
function toon(){if(!k)return;k.hidden=false;k.textContent=aan()?"Meldingen staan aan":"Meldingen aan";}
window.OneSignalDeferred=window.OneSignalDeferred||[];
OneSignalDeferred.push(async function(O){
 await O.init({appId:"39e0fae8-3bbe-4536-9c69-5a9974c4283a",serviceWorkerPath:"sw.js",serviceWorkerParam:{scope:"/"}});
 OS=O;toon();O.User.PushSubscription.addEventListener("change",toon);O.Notifications.addEventListener("permissionChange",toon);
 eersteKeer();
});
/* Eerste keer dat de app opent: meteen de vraag. iOS staat de toestemmingsvraag alleen toe na een tik,
   daarom eerst ons eigen venster; "Ja, graag" opent daarna de echte vraag van de telefoon. */
function eersteKeer(){
 var al=null;try{al=localStorage.getItem("rv-meld-gevraagd");}catch(e){}
 if(al||aan()||OS.Notifications.permissionNative!=="default")return;
 try{localStorage.setItem("rv-meld-gevraagd","1");}catch(e){}
 d.querySelector(".meld-kop").textContent="Wil je berichten ontvangen?";
 d.querySelector(".meld-tekst").textContent="Dan krijg je een seintje zodra er nieuws is van binnen de ring.";
 var u=d.querySelector(".meld-uit");u.hidden=false;u.textContent="Uitzetten kan altijd weer via het menu.";
 var b=d.querySelector(".meld-actie");b.hidden=false;b.textContent="Ja, graag";b.onclick=function(){d.close();OS.Notifications.requestPermission();};
 d.querySelector(".meld-nee").textContent="Nee, ik check het zelf";
 setTimeout(function(){if(!d.open&&!document.querySelector("dialog[open]"))d.showModal();},1200);
}
var s=document.createElement("script");s.src="https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.page.js";s.defer=true;document.head.appendChild(s);
window.ringvreesMeld=function(){
 if(!OS)return;
 d.querySelector(".meld-actie").textContent="Meldingen uit";d.querySelector(".meld-nee").textContent="Sluiten";d.querySelector(".meld-uit").textContent="Liever niet meer? Zet ze hier uit. Je kunt ze altijd weer aanzetten via het menu.";
 if(aan()){d.querySelector(".meld-kop").textContent="Meldingen staan aan";d.querySelector(".meld-tekst").textContent="Je krijgt een seintje als er groot nieuws is van binnen de ring. Niet vaker dan nodig.";d.querySelector(".meld-uit").hidden=false;var b=d.querySelector(".meld-actie");b.hidden=false;b.onclick=function(){OS.User.PushSubscription.optOut();d.close();};d.showModal();return;}
 if(OS.Notifications.permission){OS.User.PushSubscription.optIn();return;}
 if(OS.Notifications.permissionNative==="denied"){d.querySelector(".meld-kop").textContent="Meldingen staan uit";d.querySelector(".meld-tekst").textContent="Je hebt eerder nee gezegd. Zet ze aan via de instellingen van je telefoon: Meldingen, dan Ringvrees.";d.querySelector(".meld-uit").hidden=true;d.querySelector(".meld-actie").hidden=true;d.showModal();return;}
 OS.Notifications.requestPermission();
};
})();</script>
<script src="/ringcheck.js" defer></script>
<script>function loadScript(a){var b=document.getElementsByTagName("head")[0],c=document.createElement("script");c.type="text/javascript",c.src="https://tracker.metricool.com/resources/be.js",c.onreadystatechange=a,c.onload=a,b.appendChild(c)}loadScript(function(){beTracker.t({hash:"28d8b3fef356e6ce2be2234c8ee31417"})});</script>
</body>
</html>
"""


STRIPWEER = '<a class="strip-weer" id="stripW" href="/weer/" hidden><span class="sw-ic" id="stripIc"></span><span id="stripT"></span> binnen de ring<span class="sw-uit"><svg class="sw-vraag" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" role="img" aria-label="onbekend"><path d="M8 26h16a6 6 0 0 0 0-12 8 8 0 0 0-15.4 1.8A5.2 5.2 0 0 0 8 26z"/><path d="M13.6 16.4a2.4 2.4 0 1 1 3.3 2.2c-.6.3-.9.7-.9 1.3"/><path d="M16 23v.1"/></svg>buiten de ring</span></a>'

WEER = """<div class="weer" id="weer" hidden><a class="wrap weer-in" href="/weer/">
  <span class="weer-ic" id="weerIc"></span>
  <div class="weer-kol"><span class="weer-k">Binnen de ring</span><span class="weer-t" id="weerT"></span><span class="weer-c" id="weerC"></span></div>
  <div class="weer-kol weer-uit"><span class="weer-k">Buiten de ring</span><span class="weer-t">—</span><span class="weer-c" id="weerU"></span></div>
  <span class="weer-dagen" id="weerD"></span>
  <span class="weer-meer"><span class="weer-mt">Komende dagen</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h13M13 6l6 6-6 6"/></svg></span>
</a></div>
<script>(function(){
var I={zon:'<circle cx="16" cy="16" r="6"/><path d="M16 3v4M16 25v4M3 16h4M25 16h4M6.8 6.8l2.8 2.8M22.4 22.4l2.8 2.8M6.8 25.2l2.8-2.8M22.4 9.6l2.8-2.8"/>',maan:'<path d="M22 20.5A9 9 0 0 1 11.5 8a9.5 9.5 0 1 0 10.5 12.5z"/>',zonwolk:'<circle cx="12" cy="11" r="4.5"/><path d="M12 2.5v2.2M3 11h2.2M5.6 4.6l1.6 1.6M18.4 4.6l-1.6 1.6M5.6 17.4l1.6-1.6"/><path fill="#F3EDE3" d="M12 27h11a4.6 4.6 0 0 0 0-9.2 6.4 6.4 0 0 0-12.3 1.5A3.9 3.9 0 0 0 12 27z"/>',maanwolk:'<path d="M16.5 13A6.5 6.5 0 0 1 8.8 4.2a7 7 0 1 0 7.7 8.8z"/><path fill="#F3EDE3" d="M12 27h11a4.6 4.6 0 0 0 0-9.2 6.4 6.4 0 0 0-12.3 1.5A3.9 3.9 0 0 0 12 27z"/>',wolk:'<path d="M9 24h14a5 5 0 0 0 0-10 7 7 0 0 0-13.5 1.5A4.3 4.3 0 0 0 9 24z"/>',motregen:'<path d="M9 19h14a5 5 0 0 0 0-10 7 7 0 0 0-13.5 1.5A4.3 4.3 0 0 0 9 19z"/><path d="M11.5 23.5l-.6 1.6M16.5 23.5l-.6 1.6M21.5 23.5l-.6 1.6M14 27.5l-.5 1.2M19 27.5l-.5 1.2"/>',regen:'<path d="M9 19h14a5 5 0 0 0 0-10 7 7 0 0 0-13.5 1.5A4.3 4.3 0 0 0 9 19z"/><path d="M11 23l-1.5 4M16 23l-1.5 4M21 23l-1.5 4"/>',bui:'<circle cx="11" cy="9.5" r="4"/><path d="M11 2v2M3.5 9.5h2M5.7 4.2l1.4 1.4M16.3 4.2l-1.4 1.4"/><path fill="#F3EDE3" d="M11 22h12a4.6 4.6 0 0 0 0-9.2 6.4 6.4 0 0 0-12.3 1.5A3.9 3.9 0 0 0 11 22z"/><path d="M13 25l-1.2 3M18 25l-1.2 3M23 25l-1.2 3"/>',mist:'<path d="M5 12h22M8 17h19M5 22h22M9 27h15"/>',sneeuw:'<path d="M9 19h14a5 5 0 0 0 0-10 7 7 0 0 0-13.5 1.5A4.3 4.3 0 0 0 9 19z"/><path d="M11 24v.1M16 26v.1M21 24v.1M13.5 28.5v.1M18.5 28.5v.1"/>',onweer:'<path d="M9 18h14a5 5 0 0 0 0-10 7 7 0 0 0-13.5 1.5A4.3 4.3 0 0 0 9 18z"/><path d="M17 20l-3 5h4l-3 5"/>',wind:'<path d="M4 12h14a3.5 3.5 0 1 0-3.5-3.5M4 17h20a3.5 3.5 0 1 1-3.5 3.5M4 22h9"/>'};
function kies(c,dag,wind){if(wind>=50)return"wind";if(c>=95)return"onweer";if(c>=85)return"sneeuw";if(c>=80)return dag?"bui":"regen";if(c>=71)return"sneeuw";if(c>=61)return"regen";if(c>=51)return"motregen";if(c>=45)return"mist";if(c>=3)return"wolk";if(c>=1)return dag?"zonwolk":"maanwolk";return dag?"zon":"maan";}
var t={0:["Zonnig","zon","Waarschijnlijk ook zon, maar wie gaat dat checken?","Niet gecontroleerd"],1:["Licht bewolkt","wolk","Buiten de ring hebben ze vast ook iets van weer.","Niet relevant"],2:["Half bewolkt","wolk","Buiten de ring hebben ze vast ook iets van weer.","Niet relevant"],3:["Bewolkt","wolk","Buiten de ring schijnt het grijzer te zijn. Zeggen ze.","Niet relevant"],45:["Mist","mist","Buiten de ring zie je nu helemaal niks. Dus niks veranderd.","Niet zichtbaar"],48:["Mist","mist","Buiten de ring zie je nu helemaal niks. Dus niks veranderd.","Niet zichtbaar"],51:["Motregen","regen","Buiten de ring regent het harder. Wij gaan niet kijken.","Niet gemeten"],61:["Regen","regen","Buiten de ring regent het harder. Wij gaan niet kijken.","Niet gemeten"],71:["Sneeuw","sneeuw","Buiten de ring zijn de wegen onbegaanbaar. Ook zonder sneeuw.","Onbegaanbaar"],80:["Buien","regen","Blijf binnen. Binnen de ring, bedoelen we.","Niet gemeten"],95:["Onweer","onweer","Blijf binnen. Binnen de ring, bedoelen we.","Afgeraden"]};
function zoek(c){var k=[95,80,71,61,51,48,45,3,2,1,0];for(var i=0;i<k.length;i++){if(c>=k[i])return t[k[i]];}return t[3];}
fetch("https://api.open-meteo.com/v1/forecast?latitude=52.37&longitude=4.89&current=temperature_2m,weather_code,wind_speed_10m,is_day&daily=weather_code,temperature_2m_max&forecast_days=6&timezone=Europe%2FAmsterdam").then(function(r){return r.json()}).then(function(j){var c=j.current,w=zoek(c.weather_code).slice(),zin=w[2];w[1]=kies(c.weather_code,c.is_day,c.wind_speed_10m);if(!c.is_day&&c.weather_code===0)w[0]="Heldere nacht";if(c.wind_speed_10m>=50)w[0]="Harde wind";if(c.wind_speed_10m>38)zin="Harde wind. De pont naar Noord is nu een avontuur.";
document.getElementById("weerIc").innerHTML='<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+I[w[1]]+'</svg>';
document.getElementById("weerT").textContent=Math.round(c.temperature_2m)+"°";document.getElementById("weerC").textContent=w[0];document.getElementById("weerU").textContent=w[3];
var d=j.daily,n=["zo","ma","di","wo","do","vr","za"],h="";if(d&&d.time){for(var i=1;i<Math.min(6,d.time.length);i++){var ic=kies(d.weather_code[i],1,0);h+='<span class="weer-dag"><span class="weer-dn">'+n[new Date(d.time[i]+"T12:00").getDay()]+'</span><svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+I[ic]+'</svg><span class="weer-dt">'+Math.round(d.temperature_2m_max[i])+'°</span></span>';}}document.getElementById("weerD").innerHTML=h;
var sw=document.getElementById("stripW");if(sw){document.getElementById("stripIc").innerHTML='<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+I[w[1]]+'</svg>';document.getElementById("stripT").textContent=Math.round(c.temperature_2m)+"°";document.getElementById("stripIc").title=w[0];sw.hidden=false;}
document.getElementById("weer").hidden=false;}).catch(function(){});
})();</script>"""


def band(tekst):
    return f"""<section class="band"><div class="wrap">
  <div class="h">{tekst}</div>
  <a href="{IG}">Volg @ringvrees<span class="pijl">&nbsp;→</span></a>
</div></section>"""


def url_van(a):
    return f"/nieuws/{a['slug']}/"


def blok(b):
    if "p" in b:
        return f"<p>{b['p']}</p>"
    if "tussenkop" in b:
        return f"<h2 class='h'>{esc(b['tussenkop'])}</h2>"
    if "citaat" in b:
        door = f"<span class='meta'>{esc(b['door'])}</span>" if b.get("door") else ""
        return f"<blockquote>“{esc(b['citaat'])}”{'<br>' + door if door else ''}</blockquote>"
    if "getal" in b:
        return f"<div class='getal'><span class='h'>{esc(b['getal'])}</span><p>{b['tekst']}</p></div>"
    if "lijst" in b:
        cls = "lijst vink" if b.get("vinkjes") else "lijst"
        return f"<ul class='{cls}'>" + "".join(f"<li>{x}</li>" for x in b["lijst"]) + "</ul>"
    if "tabel" in b:
        t = b["tabel"]
        k = "".join(f"<th>{esc(x)}</th>" for x in t["kop"])
        r = "".join("<tr>" + "".join(f"<td data-label='{esc(t['kop'][i]) if i < len(t['kop']) else ''}'>{esc(x)}</td>" for i, x in enumerate(rij)) + "</tr>" for rij in t["rijen"])
        breed = " class='breed'" if len(t["kop"]) >= 4 else ""
        return f"<div class='tabelwrap'><table{breed}><thead><tr>{k}</tr></thead><tbody>{r}</tbody></table></div>"
    if "interview" in b:
        iv = b["interview"]
        return (f"<div class='iv-kop'><span class='kick'>Interview</span><h2 class='h'>{esc(iv['wie'])}</h2>"
                f"<p class='meta'>{esc(iv.get('waar', ''))}</p>" + (f"<p>{iv['intro']}</p>" if iv.get('intro') else "") + "</div>")
    if "vraag" in b:
        return f"<p class='iv-v'>{esc(b['vraag'])}</p>"
    if "antwoord" in b:
        wie = f"<b>{esc(b['wie'])}:</b> " if b.get("wie") else ""
        return f"<p class='iv-a'>{wie}{b['antwoord']}</p>"
    if "beeld" in b:
        bijschrift = f"<figcaption>{esc(b['onderschrift'])}</figcaption>" if b.get("onderschrift") else ""
        maat = ""
        if b["beeld"].startswith("/img/artikelen/g/"):  # knipselbeeld: maat meegeven, dan verspringt de tekst niet tijdens het laden
            from PIL import Image
            with Image.open(ROOT / b["beeld"].lstrip("/")) as im:
                maat = f" width='{im.width}' height='{im.height}' style='height:auto'"
        return f"<figure><img src='{b['beeld']}' alt='{esc(b.get('alt', ''))}' loading='lazy'{maat}>{bijschrift}</figure>"
    raise ValueError(f"onbekend blok: {b}")


def kaart(a, groot=False, kort=False):
    d = datetime.date.fromisoformat(a["datum"])
    meta = ("Bijgewerkt " + nl_datum(datetime.date.fromisoformat(a.get("bijgewerkt") or a["datum"])) + " " + (a.get("bijgewerkt") or a["datum"])[:4]) if a["type"] == "tijdloos" else (nl_datum(d) + (f", {a['tijd']}" if a.get("tijd") else ""))
    if groot:
        return f"""<div class="hero">
    <a class="heroimg" href="{url_van(a)}">{img(a, "(max-width:760px) 100vw, 640px", 'fetchpriority="high"')}</a>
    <div>
      <a class="kick" href="{rubriek_url(a['rubriek'])}">{esc(a['rubriek'])}</a>
      <a href="{url_van(a)}"><h2 class="h">{esc(a['titel'])}</h2>
      <p>{esc(a['lede'])}</p></a>
      <div class="meta">{meta}</div>
    </div>
  </div>"""
    return f"""<div class="card">
      <a class="beeld{' foto' if a.get('beeld_bron', '').startswith('Foto') else ''}" href="{url_van(a)}">{img(a, "(max-width:760px) 100vw, 360px", 'loading="lazy" decoding="async"')}</a>
      <a class="kick" href="{rubriek_url(a['rubriek'])}">{esc(a['rubriek'])}</a>
      <a href="{url_van(a)}"><h3 class="h">{esc(a['titel'])}</h3>
      {'' if kort else '<p>' + esc(a['lede']) + '</p>'}</a>
      <div class="meta">{meta}</div>
    </div>"""


def kort(t, n=160):
    """Zoekresultaat-beschrijving: Google toont zo'n 155-160 tekens. Afkappen op een hele zin, anders op een woord."""
    t = " ".join(str(t).split())
    if len(t) <= n: return t
    z = t[:n]; i = max(z.rfind(". "), z.rfind("? "), z.rfind("! "))
    if i >= 70: return z[:i + 1]
    return z[:z.rfind(" ")].rstrip(",;:") + "…"


def img(a, sizes, attrs):
    """Kopbeeld als <picture> met de behandelde WebP-versies (1600 en 800) als die er zijn."""
    v = ROOT / "img" / "artikelen" / "v" / f"{a['slug']}-800.webp"
    # ?v=<inhoudshash>: verandert alleen als de foto verandert, zodat de app een vervangen foto niet uit zijn opslag blijft tonen
    bron = ROOT / a['beeld'].lstrip("/")
    h = hashlib.md5(bron.read_bytes()).hexdigest()[:8] if bron.exists() else "0"
    fx, fy = (a.get("beeld_focus") or [0.5, 0.5])
    pos = f' style="object-position:{fx*100:.0f}% {fy*100:.0f}%"' if a.get("beeld_focus") else ""
    tag = f"<img src=\"{a['beeld']}?v={h}\" alt=\"{esc(a['beeld_alt'])}\" width=\"1600\" height=\"900\"{pos} {attrs}>"
    if not v.exists():
        return tag
    b = f"/img/artikelen/v/{a['slug']}"
    return f"<picture><source type=\"image/webp\" srcset=\"{b}-800.webp?v={h} 800w, {b}-1200.webp?v={h} 1200w, {b}-1600.webp?v={h} 1600w\" sizes=\"{sizes}\">{tag}</picture>"


def leestijd(a):
    t = " ".join(str(b.get(k, "")) for b in a["blokken"] for k in ("p", "tekst", "citaat", "antwoord"))
    return max(1, round(len(re.sub(r"<[^>]+>", " ", t).split()) / 200))


def editie(alle, vandaag):
    eerste = min(datetime.date.fromisoformat(a["datum"]) for a in alle)
    nr = (vandaag - eerste).days + 1
    return f"""<div class="editie"><div class="wrap">
  <p class="ed-naam">Ringvrees</p>
  <div class="ed-regel"><span>Vers om 12:00 · 17:00</span><span class="ed-nr">Editie nr. {nr}</span><span>Oplage: alleen binnen de A10</span></div>
</div></div>"""


EO_FORM = "8739ab38-e915-11f1-9a6f-81320acacb56"
RINGBERICHT = """<section class="rb" id="ringbericht"><div class="rb-in">
<span class="kick">Het Ringbericht</span>
<p class="rb-kop">Elke vrijdag het beste van binnen de ring in je inbox.</p>
<div class="rb-form" data-eo="8739ab38-e915-11f1-9a6f-81320acacb56"><noscript><a href="https://eomail5.com/form/8739ab38-e915-11f1-9a6f-81320acacb56">Meld je aan →</a></noscript></div>
<p class="rb-klein">Gratis. Afmelden kan altijd, ook als je verhuist naar buiten de ring.</p>
</div></section>
<script>(function(){var v=document.querySelector('.rb-form[data-eo]');if(!v)return;function laad(){if(v.dataset.geladen)return;v.dataset.geladen=1;var s=document.createElement('script');s.async=true;s.src='https://eomail5.com/form/'+v.dataset.eo+'.js';s.setAttribute('data-form',v.dataset.eo);v.appendChild(s);}
if('IntersectionObserver'in window){var o=new IntersectionObserver(function(e){if(e[0].isIntersecting){laad();o.disconnect();}},{rootMargin:'600px'});o.observe(v);}else{laad();}})();</script>"""


DEF = ('<aside class="def"><b>ringvrees</b> <i>(de; v.)</i> de aanhoudende angst om de Amsterdamse ring A10 te verlaten. '
       'Komt vooral voor bij mensen die alles wat ze nodig hebben op fietsafstand hebben. '
       '<a href="/nieuws/symptomen-van-ringvrees/">Wat is ringvrees? Herken de symptomen</a></aside>')


def google_titel(titel):
    """Google toont ongeveer 60 tekens. Is de kop te lang, neem dan het deel vóór de dubbele punt of komma."""
    t = f"{titel} | Ringvrees"
    if len(t) <= 62:
        return t
    for teken in (":", ",", " – "):
        deel = titel.split(teken)[0].strip()
        if 20 <= len(deel) and len(deel) + 12 <= 62:
            return f"{deel} | Ringvrees"
    woorden, uit = titel.split(), ""
    for w in woorden:
        if len(uit) + len(w) + 13 > 62:
            break
        uit = (uit + " " + w).strip()
    return f"{uit} | Ringvrees"


def seo_met_merk(t):
    """Eigen seo_titel krijgt ook de merknaam, zoals Google aanraadt (als het binnen ~62 tekens past)."""
    t = t.strip()
    if t.endswith("| Ringvrees") or len(t) + 12 > 62:
        return t
    return f"{t} | Ringvrees"


def artikel_pagina(a, alle, vandaag):
    d = datetime.date.fromisoformat(a["datum"])
    url = url_van(a)
    tijd = a.get("tijd") or "12:00"
    pub = datetime.datetime.fromisoformat(f"{a['datum']}T{tijd}").replace(tzinfo=ZoneInfo("Europe/Amsterdam")).isoformat()
    ld = {"@context": "https://schema.org", "@type": ["NewsArticle", "SatiricalArticle"], "headline": (a["titel"] if len(a["titel"]) <= 110 else a["titel"][:110].rsplit(" ", 1)[0]),
          "description": a["lede"], "image": [SITE + a["beeld"]] + [SITE + f"/img/artikelen/r/{a['slug']}-{r}.jpg" for r in ("4x3", "1x1") if (ROOT / "img" / "artikelen" / "r" / f"{a['slug']}-{r}.jpg").exists()], "datePublished": pub, "dateModified": datetime.datetime.fromisoformat(a["bijgewerkt"] + "T12:00").replace(tzinfo=ZoneInfo("Europe/Amsterdam")).isoformat() if a.get("bijgewerkt") else pub,
          "inLanguage": "nl-NL", "genre": "satire", "articleSection": a["rubriek"], "url": SITE + url,
          "mainEntityOfPage": SITE + url, "isAccessibleForFree": True,
          "contentLocation": {"@type": "Place", "name": "Amsterdam"},
          "author": {"@type": "Organization", "name": "Redactie Ringvrees", "url": SITE + "/over/#redactie"},
          "publisher": ORG}
    kruimel = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Ringvrees", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": a["rubriek"], "item": SITE + rubriek_url(a["rubriek"])},
        {"@type": "ListItem", "position": 3, "name": a["titel"]}]}
    extra = f'\n<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n<script type="application/ld+json">{json.dumps(kruimel, ensure_ascii=False)}</script>'
    bron = ""
    if a.get("bronnen"):  # lijst van {"naam": ..., "url": ...}: één rustige regel onderaan, zodat de tekst zelf de grap houdt
        delen = [f"<a href='{esc(x['url'])}'>{esc(x['naam'])}</a>" if x.get("url") else esc(x["naam"]) for x in a["bronnen"]]
        lijst = delen[0] if len(delen) == 1 else ", ".join(delen[:-1]) + " en " + delen[-1]
        bron = f"<p class='src'>Bronnen: {lijst}.</p>"
    elif a.get("bron"):
        b = f"<a href='{a['bron_url']}'>{esc(a['bron'])}</a>" if a.get("bron_url") else esc(a["bron"])
        bron = f"<p class='src'>Bron: {b}</p>"
    ig = ""
    rest = [x for x in alle if x["slug"] != a["slug"]]
    meer = ([x for x in rest if x["rubriek"] == a["rubriek"]] + [x for x in rest if x["rubriek"] != a["rubriek"]])[:3]
    meer_html = ""
    if meer:
        meer_html = "<div class='wrap'><div class='sec'><h2 class='h'>Lees ook</h2></div><div class='grid'>" + "".join(kaart(x) for x in meer) + "</div></div>"
    beeldbron = f"<figcaption>{esc(a['beeld_bron'])}</figcaption>" if a.get("beeld_bron") else ""
    meta = ("Bijgewerkt op " + nl_datum(datetime.date.fromisoformat(a.get("bijgewerkt") or a["datum"])) + " " + (a.get("bijgewerkt") or a["datum"])[:4]) if a["type"] == "tijdloos" else (f'<time datetime="{datetime.datetime.fromisoformat(a["datum"] + "T" + (a.get("tijd") or "12:00")).replace(tzinfo=__import__("zoneinfo").ZoneInfo("Europe/Amsterdam")).isoformat()}">' + nl_datum(d, True) + f" {d.year}" + (f", {a['tijd']}" if a.get("tijd") else "") + "</time>")
    return (kop(seo_met_merk(a["seo_titel"]) if a.get("seo_titel") else google_titel(a["titel"]), a.get("seo_beschrijving") or a["lede"], url, a["beeld"], extra, deel=DEEL.pad(a)) + balk(vandaag) + f"""
<article class="art">
  <a class="kick" href="{rubriek_url(a['rubriek'])}">{esc(a['rubriek'])}</a>
  <h1 class="h">{esc(a['titel'])}</h1>
  <p class="lede">{esc(a['lede'])}</p>
  <div class="meta">{meta} · <a href="/over/#redactie" rel="author">Redactie Ringvrees</a></div>
  {tb_badge(a)}
</article>
<figure class="kopbeeld"><div class="kb">{img(a, "(max-width:1040px) 100vw, 1000px", 'fetchpriority="high"')}</div>{beeldbron}</figure>
<article class="art body">
  {''.join(blok(b) for b in a['blokken'])}
  <div class="share"><b>{esc(a.get('doorstuur', 'Stuur door naar je huisgenoot'))}</b><a href="https://wa.me/?text={esc(SITE + url)}">WhatsApp</a><button type="button" class="kopieer" aria-label="Kopieer link" title="Kopieer link" data-url="{SITE}{url}" onclick="var k=this;navigator.clipboard.writeText(k.dataset.url).then(function(){{k.classList.add('ok');k.setAttribute('title','Gekopieerd');setTimeout(function(){{k.classList.remove('ok');k.setAttribute('title','Kopieer link')}},2000)}})"><svg class="ic-link" viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" d="M10 14a4.5 4.5 0 0 0 6.4 0l3.2-3.2a4.5 4.5 0 0 0-6.4-6.4L12 5.6M14 10a4.5 4.5 0 0 0-6.4 0l-3.2 3.2a4.5 4.5 0 0 0 6.4 6.4l1.2-1.2"/></svg><svg class="ic-ok" viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" d="M5 12.5l4.5 4.5L19 7.5"/></svg></button>{ig}</div>
  {bron}
  {DEF if a['slug'] != 'symptomen-van-ringvrees' else ''}
</article>
{RINGBERICHT}
""" + meer_html + band("Morgen weer vers nieuws van binnen de ring.") + VOET)


def tb_badge(a):
    """Stempel bovenaan elk Telbureau-artikel: maakt van elke index een deel van de reeks."""
    ix = a.get("index")
    if not ix:
        return ""
    return (f"<a class='tb-badge' href='/telbureau/'><span class='tb-b-merk'>Het Ringvrees Telbureau</span>"
            f"<b>Meting nr. {ix['nr']:02d}</b><span class='tb-b-uit'>Volkomen onwetenschappelijk · alle indexen</span></a>")


TB_ICONEN = {
 "Turflijst": "<svg viewBox='0 0 64 64'><g stroke='currentColor' stroke-width='4.5' stroke-linecap='round'><path d='M12 14v36M22 14v36M32 14v36M42 14v36M6 44L50 18'/></g></svg>",
 "Stopwatch": "<svg viewBox='0 0 64 64' fill='none' stroke='currentColor' stroke-width='4.5' stroke-linecap='round'><circle cx='32' cy='36' r='20'/><path d='M32 36V24M26 8h12M32 8v8M48 18l4-4'/></svg>",
 "Thermosfles": "<svg viewBox='0 0 64 64' fill='none' stroke='currentColor' stroke-width='4.5' stroke-linejoin='round'><rect x='20' y='16' width='24' height='42' rx='6'/><rect x='24' y='6' width='16' height='10' rx='3'/><path d='M20 30h24' /></svg>",
 "Echte cijfers": "<svg viewBox='0 0 64 64' fill='none' stroke='currentColor' stroke-width='4.5' stroke-linecap='round' stroke-linejoin='round'><path d='M14 6h26l10 10v42H14z'/><path d='M40 6v10h10M22 46V36M32 46V28M42 46V40'/></svg>",
}


def telbureau(alle, vandaag):
    """De verzamelpagina /telbureau/: alle indexen, de laatste meting, de meetkalender en de werkwijze."""
    ix = [a for a in alle if a.get("index")]
    ix.sort(key=lambda a: a["index"]["nr"], reverse=True)
    namen = {a["index"]["naam"] for a in ix}
    cfg = json.loads((ROOT / "_bron" / "telbureau.json").read_text(encoding="utf-8"))
    komend = [k for k in cfg["kalender"] if k["naam"] not in namen and k["datum"] >= vandaag.isoformat()]
    buurten = {b for a in ix for b, _ in a["index"].get("ranglijst", [])}
    getal = lambda x: float(re.sub(r"[^0-9,.]", "", str(x)).replace(",", "."))

    def balken(a, n=7):
        rl = a["index"].get("ranglijst", [])[:n]
        top = max((getal(c) for _, c in rl), default=1) or 1  # balk = waarde gedeeld door de hoogste (eenheid mag € of cijfer zijn)
        return "<ol class='tb-balken'>" + "".join(
            f"<li{' class=win' if i == 0 else ''}><span class='tb-pl'>{i + 1}</span><span class='tb-bu'>{esc(b)}</span>"
            f"<span class='tb-bar'><i style='width:{getal(c) / top * 100:.0f}%'></i></span><span class='tb-c h'>{esc(c)}</span></li>"
            for i, (b, c) in enumerate(rl)) + "</ol>"

    def datum_kort(d):
        d = datetime.date.fromisoformat(d)
        return f"<span class='tb-dag'>{['ma','di','wo','do','vr','za','zo'][d.weekday()]}</span><span class='tb-dnr'>{d.day}</span><span class='tb-mnd'>{nl_datum(d).split()[-1][:3]}</span>"

    delen = []
    if ix:
        a = ix[0]; r = a["index"]
        win, wc = r["ranglijst"][0]
        delen.append(f"""<section class="tb-laatst">
  <div class="tb-sec"><span class="tb-label">Laatste meting</span><span class="meta">Nr. {r['nr']:02d} · {nl_datum(datetime.date.fromisoformat(a['datum']), True)}</span></div>
  <div class="tb-laatst-in">
    <a class="tb-foto" href="{url_van(a)}">{img(a, "(max-width:820px) 100vw, 520px", 'loading="lazy" decoding="async"')}<span class="tb-win"><b class="h">{esc(wc)}</b><span>{esc(win)}</span></span></a>
    <div class="tb-rapport">
      <p class="tb-naam">{esc(r['naam'])}</p>
      <a href="{url_van(a)}"><h2 class="h">{esc(a['titel'])}</h2></a>
      <p class="tb-eenheid">Eenheid: {esc(r['eenheid'])}</p>
      {balken(a)}
      <a class="tb-lees" href="{url_van(a)}">Lees het meetrapport</a>
    </div>
  </div>
</section>""")
    else:
        delen.append("<section class='tb-laatst'><div class='tb-sec'><span class='tb-label'>Eerste meting</span></div>"
                     "<p class='tb-leeg h'>De eerste index verschijnt woensdag om 12:00. De turflijst ligt klaar, de thermosfles is gevuld.</p></section>")
    if len(ix) > 1:
        delen.append("<section><div class='tb-sec'><span class='tb-label'>Alle indexen</span><span class='meta'>Het archief van het Telbureau</span></div><div class='tb-archief'>" + "".join(
            f"""<a class="tb-kaart" href="{url_van(a)}"><span class="tb-nr">Nr. {a['index']['nr']:02d}</span>
  <span class="tb-kn">{esc(a['index']['naam'])}</span>
  <span class="tb-kw"><b class="h">{esc(a['index']['ranglijst'][0][1])}</b>{esc(a['index']['ranglijst'][0][0])}</span>
  <span class="tb-kl">Laatste: {esc(a['index']['ranglijst'][-1][0])} {esc(a['index']['ranglijst'][-1][1])}</span>
  <span class="meta">{nl_datum(datetime.date.fromisoformat(a['datum']))} {a['datum'][:4]}</span></a>""" for a in ix) + "</div></section>")
    if komend:
        delen.append("<section><div class='tb-sec'><span class='tb-label'>Meetkalender</span><span class='meta'>Binnenkort</span></div><ol class='tb-kalender'>" + "".join(
            f"""<li{' class="geheim"' if k.get('geheim') else ''}><div class="tb-datum">{datum_kort(k['datum'])}</div><div><p class="tb-kn h">{esc((k.get('geheim') or k)['naam'])}</p><p class="tb-vraag">{esc((k.get('geheim') or k)['vraag'])}</p></div>
  <div class="tb-instr"><span>Instrument</span><b>{esc((k.get('geheim') or k)['instrument'])}</b></div><span class="tb-status">{'Topgeheim' if k.get('geheim') else 'In voorbereiding'}</span></li>""" for k in komend[:6]) + "</ol></section>")
    werk = [("Turflijst", "We staan er zelf bij. Om 08:20 bij het schoolhek, om 07:45 bij de pont, op het drukste moment van de dag."),
            ("Stopwatch", "Wachten meten we in minuten en seconden, niet in gevoel. Het gevoel komt er daarna vanzelf bij."),
            ("Echte cijfers", "Bestaan er echte cijfers van de gemeente, makelaars of het CBS, dan gebruiken we die en zeggen we waar ze vandaan komen."),
            ("Thermosfles", "Meten is wachten. Zonder koffie geen index. De thermosfles is daarom ons belangrijkste meetinstrument.")]
    delen.append("<section class='tb-werk'><div class='tb-sec'><span class='tb-label'>Werkwijze</span><span class='meta'>Hoe het Telbureau meet</span></div><div class='tb-werk-in'>" + "".join(
        f"<div><span class='tb-ic'>{TB_ICONEN[t]}</span><h3 class='h'>{t}</h3><p>{x}</p></div>" for t, x in werk) +
        "</div><p class='tb-regel h'>Echte cijfers noemen we echt. Geschat is geschat. De conclusie is altijd satire.</p></section>")
    delen.append("""<section class="tb-mee"><div><span class="tb-label">Meet mee</span><h2 class="h">Moet er in jouw buurt iets geteld worden?</h2>
<p>Labradoodles per park, rolkoffers per uur, of de keren dat iemand ‘ik woon hier al twintig jaar’ zegt op een buurtavond. Tip het Telbureau. Wij komen kijken, met de thermosfles.</p></div>
<a class="tb-knop" id="tbm" href="/over/#contact">Tip een index →</a></section>
<script>(function(){var a=document.getElementById("tbm"),e="hallo"+"@"+["ringvrees","nl"].join(".");a.href="mai"+"lto:"+e+"?subject=Tip%20voor%20het%20Telbureau";})();</script>""")
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Het Ringvrees Telbureau", "url": SITE + "/telbureau/",
          "inLanguage": "nl-NL", "genre": "satire", "isPartOf": {"@id": SITE + "/#site"}, "publisher": ORG,
          "description": "Het satirische meetinstituut van Ringvrees, met indexen over Amsterdam binnen de ring.",
          "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE + url_van(a), "name": a["index"]["naam"]} for i, a in enumerate(ix)]}}
    extra = f'\n<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
    n = len(ix)
    html = (kop("Het Ringvrees Telbureau: de indexen van Amsterdam | Ringvrees",
                "Het Ringvrees Telbureau telt wat niemand telt: bakfietsen, havercappuccino's, bouwhekken en wachtrijen in Amsterdam. Echte cijfers, onwetenschappelijke conclusies.",
                "/telbureau/", ix[0]["beeld"] if ix else None, extra) + balk(vandaag) + f"""
<section class="tb-kop"><div class="wrap tb-kop-in">
  <div class="tb-merk"><span>Het Ringvrees Telbureau</span><span>Opgericht 2026 · Gevestigd binnen de A10</span></div>
  <h1 class="h">Wij tellen wat niemand telt.</h1>
  <p class="tb-lede">Het CBS telt inwoners, banen en huizen. Wij tellen bakfietsen, havercappuccino’s en bouwhekken. Zodra er iets opvallends uitkomt, publiceert het Telbureau een nieuwe index, gemeten binnen de ring met een turflijst, een stopwatch en een thermosfles.</p>
  <div class="tb-stempel">Volkomen<br>onweten&shy;schappelijk</div>
  <dl class="tb-cijfers"><div><dt class="h">{n}</dt><dd>{'index' if n == 1 else 'indexen'} gepubliceerd</dd></div><div><dt class="h">{len(buurten)}</dt><dd>buurten gemeten</dd></div><div><dt class="h">0</dt><dd>keer buiten de ring geweest</dd></div><div><dt class="h">{max(1, n)}</dt><dd>{'thermosfles' if max(1, n) == 1 else 'thermosflessen'} leeggedronken</dd></div></dl>
</div></section>
<main class="wrap tb">{''.join(delen)}</main>""" + band("Liever ook nooit de ring uit?<br>Volg het nieuws waar je het al leest.") + VOET)
    d = ROOT / "telbureau"; d.mkdir(exist_ok=True)
    (d / "index.html").write_text(html, encoding="utf-8")
    return ["/telbureau/"]


def dubbele_kopfotos(alle):
    """Twee artikelen met dezelfde (of bijna dezelfde) kopfoto mag niet: de bouw stopt met een FOUT.
    Vergelijkt een kleine grijswaarde-afdruk (16x9) van elke kopfoto; tot 6 verschillende vakjes geldt als dezelfde foto."""
    from PIL import Image
    afdruk = {}
    for a in alle:
        p = ROOT / a["beeld"].lstrip("/")
        if not p.exists():
            continue
        g = Image.open(p).convert("L").resize((16, 9))
        px = list(g.get_flattened_data() if hasattr(g, "get_flattened_data") else g.getdata()); m = sum(px) / len(px)
        afdruk[a["slug"]] = [x > m for x in px]
    fout = []
    s = sorted(afdruk)
    for i in range(len(s)):
        for j in range(i + 1, len(s)):
            if sum(x != y for x, y in zip(afdruk[s[i]], afdruk[s[j]])) <= 6:
                fout.append(f"FOUT: dubbele kopfoto: {s[i]} en {s[j]} gebruiken dezelfde foto. Kies voor het nieuwste artikel een andere foto (zie tools/gebruikte_fotos.txt).")
    if fout:
        print("\n".join(fout)); _sys.exit(1)


def archief(alle, vandaag):
    """/archief/: alle nieuwsberichten per dag, zodat de homepage alleen de laatste week toont."""
    nieuws = [a for a in alle if a["type"] == "nieuws"]
    html = (kop("Alle artikelen | Ringvrees", "Alle satirische nieuwsberichten van Ringvrees over Amsterdam, per dag.", "/archief/")
            + balk(vandaag) + "<main class='wrap'><div class='sec'><h1 class='h'>Alle artikelen</h1><span class='meta'>Per dag, het nieuwste eerst</span></div>"
            + eerder(nieuws) + "</main>" + band("Liever ook nooit de ring uit?<br>Volg het nieuws waar je het al leest.") + VOET)
    d = ROOT / "archief"; d.mkdir(exist_ok=True)
    (d / "index.html").write_text(html, encoding="utf-8")
    return ["/archief/"]


def home(alle, vandaag):
    nieuws = [a for a in alle if a["type"] == "nieuws"]
    tijdloos = [a for a in alle if a["type"] == "tijdloos"]
    ld = {"@context": "https://schema.org", "@graph": [dict(ORG, **{"@id": SITE + "/#org"}),
          {"@type": "WebSite", "@id": SITE + "/#site", "name": "Ringvrees", "alternateName": "Ringvrees.nl", "url": SITE + "/",
           "inLanguage": "nl-NL", "publisher": {"@id": SITE + "/#org"},
           "description": "Satirisch nieuws uit Amsterdam, zoals het écht voelt binnen de A10."}]}
    extra = f'\n<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
    delen = [kop("Ringvrees – Satirisch nieuws uit Amsterdam, binnen de A10",
                 "Ringvrees brengt dagelijks satirisch nieuws uit Amsterdam: gebaseerd op echt nieuws, maar dan zoals het écht voelt binnen de A10.",
                 "/", None, extra), balk(vandaag, home=True), WEER, "<main class='wrap'>"]
    if nieuws:
        delen.append(kaart(nieuws[0], groot=True))
    if nieuws[1:]:
        delen.append("<div class='alleen-breed'><div class='grid kop3' id='nieuws'>"
                     + "".join(kaart(a, kort=True) for a in nieuws[1:4]) + "</div></div>")
        # mobiel: alles na het hoofdartikel in de lijst; op desktop staan de eerste drie al als kaart
        grens = (vandaag - datetime.timedelta(days=6)).isoformat()
        recent = [a for a in nieuws[1:] if a["datum"] >= grens]
        delen.append(eerder(recent, dubbel=3))
        ouder = len(nieuws) - 1 - len(recent)
        if ouder > 0:
            delen.append(f"<p class='naar-archief'><a href='/archief/'>Al het eerdere nieuws van binnen de ring</a></p>")
    if tijdloos:
        delen.append("<div class='sec' id='handboek'><h2 class='h'>Handboek</h2><span class='meta'>Alles wat je moet weten binnen de A10</span></div><div class='grid'>"
                     + "".join(kaart(a) for a in tijdloos) + "</div>")
    delen.append("</main>")
    delen.append(RINGBERICHT)
    delen.append(band("Liever ook nooit de ring uit?<br>Volg het nieuws waar je het al leest."))
    delen.append(VOET)
    return "\n".join(delen)


def eerder(items, dubbel=0):
    """Nieuwsberichten als compacte lijst, per dag een kopje (zoals een nieuwsoverzicht).
    De eerste `dubbel` berichten staan op desktop al als kaart: die regels (en een dagkopje
    met alleen zulke regels) zijn alleen op mobiel zichtbaar."""
    dagen = {}
    for i, a in enumerate(items):
        dagen.setdefault(a["datum"], []).append(i)
    uit, dag = ["<div class='eerder'>"], None
    for i, a in enumerate(items):
        if a["datum"] != dag:
            if dag: uit.append("</ul>")
            dag = a["datum"]
            mob = " alleen-mobiel" if all(j < dubbel for j in dagen[dag]) else ""
            uit.append(f"<h3 class='e-dag{mob}'>{nl_datum(datetime.date.fromisoformat(dag), True)}</h3><ul class='e-lijst{mob}'>")
        mob = " class='alleen-mobiel'" if i < dubbel else ""
        uit.append(f"""<li{mob}><a class="e-img" href="{url_van(a)}">{img(a, "160px", 'loading="lazy" decoding="async"')}</a>
  <div><a class="kick" href="{rubriek_url(a['rubriek'])}">{esc(a['rubriek'])}</a>
  <a class="e-t" href="{url_van(a)}">{esc(a['titel'])}</a>
  <div class="meta">{a.get('tijd', '')}</div></div></li>""")
    uit.append("</ul></div>")
    return "\n".join(uit)

def lijst_pagina(titel, intro, url, items, vandaag, seo_titel=None, seo_beschrijving=None):
    return (kop(seo_titel or f"{titel} | Ringvrees", seo_beschrijving or intro, url) + balk(vandaag) + f"""
<main class="wrap"><div class="sec" style="margin-top:44px"><h1 class="h" style="font-size:44px">{esc(titel)}</h1></div>
<p class="intro">{esc(intro)}</p>
{items}
</main>""" + band("Liever ook nooit de ring uit?<br>Volg het nieuws waar je het al leest.") + VOET)


def over(vandaag):
    ld = {"@context": "https://schema.org", "@type": "AboutPage", "url": SITE + "/over/", "name": "Over Ringvrees",
          "inLanguage": "nl-NL", "about": ORG, "mainEntity": {"@type": "DefinedTerm", "name": "ringvrees",
          "description": "De aanhoudende angst om de Amsterdamse ring A10 te verlaten. Ook: de naam van een satirisch nieuwsplatform uit Amsterdam.",
          "inDefinedTermSet": "Amsterdams"}}
    extra = f'\n<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
    d = ROOT / "over"; d.mkdir(exist_ok=True)
    (d / "index.html").write_text(kop("Wat is Ringvrees? Satirisch nieuws uit Amsterdam | Ringvrees",
        "Ringvrees is een satirisch nieuwsplatform uit Amsterdam. En ringvrees (de; v.) is de angst om de ring A10 te verlaten.",
        "/over/", None, extra) + balk(vandaag) + f"""
<article class="art">
  <span class="kick">Over ons</span>
  <h1 class="h">Wat is Ringvrees?</h1>
  <p class="lede">Ringvrees is satirisch nieuws uit Amsterdam. Elke dag echt Amsterdams nieuws, maar dan zoals het écht voelt binnen de A10.</p>
</article>
<article class="art body">
  <h2 class="h">Het woord</h2>
  <p><b>ringvrees</b> (de; v.) is de aanhoudende angst om de Amsterdamse ring A10 te verlaten. Het treft vooral mensen die binnen de ring wonen en alles wat ze nodig hebben op fietsafstand hebben. Amstelveen voelt als buitenland, Almere als een expeditie. Er bestaat geen zalfje voor en de meeste patiënten willen er ook niet van af.</p>
  <p>Herkent u zichzelf? Lees dan <a href="/nieuws/symptomen-van-ringvrees/">de bijsluiter met alle symptomen</a>.</p>
  <h2 class="h" id="werkwijze">Het platform</h2>
  <p>Ringvrees neemt elke dag het grootste Amsterdamse nieuws en vertelt het zoals het binnen de A10 voelt. Elk nieuwsstuk begint bij echt Amsterdams nieuws. We schrijven alles in eigen woorden, nemen geen teksten over en gebruiken alleen rechtenvrije foto’s. De rest is satire. Verzonnen bronnen zijn altijd anoniem en echte mensen leggen we nooit woorden in de mond.</p>
  <p>Je vindt Ringvrees op <a href="{IG}">Instagram (@ringvrees)</a>, op <a href="{FB}">Facebook</a>, <a href="https://www.tiktok.com/@ringvrees">TikTok</a>, <a href="https://www.youtube.com/@ringvrees">YouTube</a> en hier op ringvrees.nl, met elke dag nieuwe verhalen.</p>
  <h2 class="h" id="redactie">De redactie</h2>
  <p>Ringvrees wordt gemaakt door een kleine redactie die vergadert in een bakfiets ergens aan de gracht, veilig binnen de ring. In de bak passen precies drie redacteuren, dus groter dan dit worden we nooit. Elke ochtend begint met koffie van het tentje op de hoek en de vraag of iemand vandaag écht naar Noord moet. Het antwoord is altijd nee, maar voor de zekerheid volgen we de dienstregeling van de pont alsof het beurskoersen zijn. Onze verslaggevers komen nooit verder dan de A10 en een trip naar Sloterdijk geldt als dienstreis met gevarentoeslag. Alles wat we schrijven gaat langs een eindredacteur die Amstelveen nog steeds een verzonnen plaats noemt. Wel zo netjes: bij nieuws van één medium zetten we de bron eronder.</p>
  <p>Gemaakt met hulp van software, eindredactie Ringvrees.</p>
  <h2 class="h" id="privacy">Privacy</h2>
  <p><strong>Wie.</strong> Ringvrees is van Wolter Kok. Vragen over je gegevens? Mail ons, het adres staat hieronder bij <a href="#contact">Contact</a>.</p>
  <p><strong>De site.</strong> We tellen hoeveel mensen Ringvrees lezen met de bezoekersteller van Metricool. Die werkt zonder cookies, slaat niets op je apparaat op en volgt je niet over andere sites. Daarom zie je hier ook geen cookiebanner. De site staat bij GitHub en het weer komt van Open-Meteo. Zij zien daarbij je IP-adres, want anders weten ze niet waar het antwoord heen moet. We gebruiken dit om de site te laten werken en te zien of iemand hem leest. Dat is ons gerechtvaardigd belang.</p>
  <p><strong>De app.</strong> De iPhone-app haalt dezelfde pagina’s op, maar zonder bezoekersteller. Bewaarde en gelezen stukken staan alleen op je eigen toestel, en in je eigen reservekopie als je die maakt. Verwijder je de app, dan zijn ze weg. Zet je de site op je beginscherm, dan bewaart je telefoon de laatst gelezen pagina’s, zodat ze ook zonder bereik openen. Dat blijft op je eigen toestel.</p>
  <p><strong>Ringcheck.</strong> We vragen pas om je locatie als je zelf de Ringcheck doet. De uitslag wordt op je eigen toestel berekend. Je locatie gaat nergens heen en wordt niet bewaard.</p>
  <p><strong>Meldingen.</strong> Alleen als je ze zelf aanzet. In de iPhone-app uit de App Store kijkt je telefoon dan zelf af en toe op ringvrees.nl of er nieuws is. Daar komt geen ander bedrijf aan te pas. Heb je de site op je beginscherm gezet, dan bewaart OneSignal, een Amerikaans bedrijf, een abonnement voor je toestel, met technische gegevens maar zonder naam of mailadres. Uitzetten kan altijd in het menu of in de instellingen van je telefoon. Wil je dat we dat abonnement ook verwijderen, mail ons dan.</p>
  <p><strong>Het Ringbericht.</strong> Meld je je aan voor de nieuwsbrief, dan bewaart EmailOctopus je mailadres tot je je afmeldt. Dat kan in elke mail.</p>
  <p><strong>Je rechten.</strong> Je mag je gegevens inzien, laten verbeteren of laten verwijderen, en je toestemming altijd intrekken. Eén mail is genoeg. Kom je er met ons niet uit, dan kun je klagen bij de Autoriteit Persoonsgegevens.</p>
  <h2 class="h" id="contact">Contact</h2>
  <p>Tip, klacht of een buurman die nooit de ring uit gaat? Mail naar <a id="m2" href="#">hallo [at] ringvrees [punt] nl</a>. Zit er een fout in de feiten waar een stuk mee begint? Dan zetten we het recht, sneller dan de gemeente een brug repareert.</p>
</article>
<script>(function(){{var a=document.getElementById("m2"),e="hallo"+"@"+["ringvrees","nl"].join(".");a.textContent=e;a.href="mai"+"lto:"+e;}})();</script>
""" + band("Liever ook nooit de ring uit?<br>Volg het nieuws waar je het al leest.") + VOET, encoding="utf-8")
    return ["/over/"]


def test_pagina(vandaag):
    d = ROOT / "test"; d.mkdir(exist_ok=True)
    inhoud = (ROOT / "_bron" / "test.html").read_text(encoding="utf-8")
    (d / "index.html").write_text(kop("Heb jij ringvrees? Doe de test | Ringvrees",
        "Tien vragen, één minuut: hoe erg is jouw angst om de Amsterdamse ring A10 te verlaten? Doe de ringvrees-test en deel je uitslag.",
        "/test/") + balk(vandaag) + inhoud + band("Liever ook nooit de ring uit?<br>Volg het nieuws waar je het al leest.") + VOET, encoding="utf-8")
    return ["/test/"]


def afstand_pagina(vandaag):
    d = ROOT / "afstand"; d.mkdir(exist_ok=True)
    inhoud = (ROOT / "_bron" / "afstand.html").read_text(encoding="utf-8")
    (d / "index.html").write_text(kop("Sta jij binnen de ring? De Ringcheck | Ringvrees",
        "Check met één tik of je binnen of buiten de Amsterdamse ring A10 staat. Plus wat dat over je zegt.",
        "/afstand/") + balk(vandaag) + inhoud + band("Liever ook nooit de ring uit?<br>Volg het nieuws waar je het al leest.") + VOET, encoding="utf-8")
    return ["/afstand/"]


def weer_pagina(vandaag):
    d = ROOT / "weer"; d.mkdir(exist_ok=True)
    inhoud = (ROOT / "_bron" / "weer.html").read_text(encoding="utf-8")
    (d / "index.html").write_text(kop("Weer in Amsterdam: de komende dagen binnen de ring | Ringvrees",
        "Het weerbericht voor Amsterdam binnen de A10, voor de komende vijf dagen. Voor het weer buiten de ring zoekt u het zelf maar uit.",
        "/weer/") + balk(vandaag) + inhoud + band("Liever ook nooit de ring uit?<br>Volg het nieuws waar je het al leest.") + VOET, encoding="utf-8")
    return ["/weer/"]


def pagina_404(vandaag):
    inhoud = """<section class="wrap" style="padding:70px 24px 80px;max-width:760px">
  <span class="kick">Fout 404</span>
  <h1 class="h" style="font-size:52px;margin:18px 0 16px">Deze pagina ligt buiten de ring</h1>
  <p style="font:500 19px/1.55 Inter;color:#111012;margin-bottom:28px">Wij gaan er ook niet heen. Misschien is de link verhuisd, misschien heeft hij nooit bestaan. Hoe dan ook: binnen de ring is genoeg te lezen.</p>
  <p style="display:flex;gap:12px;flex-wrap:wrap"><a class="kick" style="font-size:14px;padding:12px 16px" href="/">Terug naar het nieuws →</a><a class="kick" style="font-size:14px;padding:12px 16px;background:var(--ink)" href="/test/#vragen">Doe de ringvrees-test →</a></p>
</section>"""
    html = kop("Pagina niet gevonden | Ringvrees", "Deze pagina ligt buiten de ring.", "/404.html",
               extra='\n<meta name="robots" content="noindex">') + balk(vandaag) + inhoud + VOET
    (ROOT / "404.html").write_text(html, encoding="utf-8")


def pagina_offline(vandaag):
    """Wat de web-app laat zien als er geen bereik is en de pagina nog niet bewaard was."""
    inhoud = """<section class="wrap" style="padding:70px 24px 80px;max-width:760px">
  <span class="kick">Geen verbinding</span>
  <h1 class="h" style="font-size:52px;margin:18px 0 16px">Je staat buiten de ring</h1>
  <p style="font:500 19px/1.55 Inter;color:#111012;margin-bottom:28px">Tenminste, zo voelt het: er is geen internet. Waarschijnlijk zit je in de IJtunnel of op de pont naar Noord. Stukken die je eerder las kun je gewoon openen. Zodra je weer bereik hebt, is het nieuws er ook weer.</p>
  <p style="display:flex;gap:12px;flex-wrap:wrap"><a class="kick" style="font-size:14px;padding:12px 16px" href="/" onclick="event.preventDefault();location.reload()">Probeer opnieuw →</a></p>
</section>"""
    d = ROOT / "offline"; d.mkdir(exist_ok=True)
    (d / "index.html").write_text(kop("Geen verbinding | Ringvrees", "Je staat buiten de ring. Of je hebt geen bereik.", "/offline/",
        extra='\n<meta name="robots" content="noindex">') + balk(vandaag) + inhoud + VOET, encoding="utf-8")


def feed(alle):
    from email.utils import format_datetime
    items = ""
    for a in alle[:20]:
        dt = datetime.datetime.fromisoformat(f"{a['datum']}T{a.get('tijd') or '12:00'}").replace(tzinfo=ZoneInfo("Europe/Amsterdam"))
        items += (f"<item><title>{esc(a['titel'])}</title><link>{SITE}{url_van(a)}</link><guid>{SITE}{url_van(a)}</guid>"
                  f"<pubDate>{format_datetime(dt)}</pubDate><category>{esc(a['rubriek'])}</category>"
                  f"<description>{esc(a['lede'])}</description>"
                  f"<enclosure url=\"{SITE}{a['beeld']}\" type=\"image/jpeg\" length=\"{(ROOT / a['beeld'].lstrip('/')).stat().st_size}\"/></item>\n")
    (ROOT / "feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>
<title>Ringvrees</title><link>{SITE}/</link><language>nl-nl</language>
<description>Satirisch Amsterdams nieuws zoals het écht voelt binnen de A10.</description>
<atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>
{items}</channel></rss>
""", encoding="utf-8")


def eerlijke_datum(urls, vandaag):
    """Lastmod verandert alleen als de inhoud echt veranderde (de datum in de balk telt niet mee)."""
    import hashlib, re as _re
    f = ROOT / "_bron" / "lastmod.json"
    oud = json.loads(f.read_text()) if f.exists() else {}
    nieuw = {}
    for u in urls:
        p = ROOT / u.lstrip("/") / "index.html"
        if not p.exists():
            continue
        t = _re.sub(r'<div class="strip">.*?</div></div>', "", p.read_text(encoding="utf-8"), flags=_re.S)
        h = hashlib.sha1(t.encode()).hexdigest()[:12]
        nieuw[u] = oud[u] if u in oud and oud[u][0] == h else [h, vandaag.isoformat()]
    f.write_text(json.dumps(nieuw, indent=1, ensure_ascii=False))
    return {u: v[1] for u, v in nieuw.items()}


# Uitleg per rubriek (intro op de pagina en omschrijving voor Google). Nieuwe rubriek? Voeg hem toe in _bron/rubrieken.json.
# versie van style.css, zodat browsers na een wijziging meteen de nieuwe opmaak laden
CSS_V = hashlib.sha1((ROOT / 'style.css').read_bytes()).hexdigest()[:8]
_rf = ROOT / "_bron" / "rubrieken.json"
RUBRIEKEN = json.loads(_rf.read_text(encoding="utf-8")) if _rf.exists() else {}


def rubrieken(alle, vandaag):
    per = {}
    for a in alle:
        per.setdefault(a["rubriek"], []).append(a)
    for r, arts in per.items():
        if r == "Telbureau":
            continue
        if r == "Buitenringer":
            buitenringer(arts, vandaag)
            continue
        d = ROOT / "rubriek" / rslug(r); d.mkdir(parents=True, exist_ok=True)
        grid = "<div class='grid'>" + "".join(kaart(a) for a in arts) + "</div>"
        info = RUBRIEKEN.get(r, {})
        intro = info.get("intro") or f"Alle artikelen van Ringvrees in de rubriek {r}: echt Amsterdams nieuws, maar dan zoals het voelt binnen de A10."
        (d / "index.html").write_text(lijst_pagina(r, intro, rubriek_url(r), grid, vandaag,
            seo_titel=f"{r}: satirisch nieuws uit Amsterdam | Ringvrees",
            seo_beschrijving=info.get("omschrijving") or f"Alle artikelen van Ringvrees in de rubriek {r}: echt Amsterdams nieuws, maar dan zoals het voelt binnen de A10. Droog, flauw en elke dag nieuw."), encoding="utf-8")
    tegels = "<div class='rubrieken'>" + "".join(
        f"<a href='{rubriek_url(r)}'><span class='kick'>{esc(r)}</span><b>{len(v)} {'artikel' if len(v) == 1 else 'artikelen'}</b></a>"
        for r, v in sorted(per.items(), key=lambda x: (-len(x[1]), x[0]))) + "</div>"
    d = ROOT / "rubrieken"; d.mkdir(exist_ok=True)
    namen = sorted(per)
    opsomming = ", ".join(namen[:-1]) + " en " + namen[-1] if len(namen) > 1 else namen[0]
    (d / "index.html").write_text(lijst_pagina("Rubrieken", "Alle onderwerpen van binnen de A10 op een rij.", "/rubrieken/", tegels, vandaag,
        seo_titel="Alle rubrieken: satirisch nieuws uit Amsterdam | Ringvrees",
        seo_beschrijving=f"Alle rubrieken van Ringvrees op een rij: {opsomming}. Satirisch nieuws uit Amsterdam, gezien van binnen de ring A10."[:158]), encoding="utf-8")
    return ["/rubrieken/"] + [rubriek_url(r) for r in per if r != "Telbureau"]


RING_PUNTEN = [tuple(map(float, p)) for p in re.findall(r"\[(5\d\.\d+),\s*(4\.\d+)\]", (ROOT / "ringcheck.js").read_text(encoding="utf-8").split("var RING=")[-1].split("];")[0])]


def km_buiten_ring(lat, lon):
    """Hemelsbreed tot het dichtstbijzijnde punt van de A10, zoals de Ringcheck rekent."""
    import math
    def km(a1, o1, a2, o2):
        r = math.pi / 180
        x = (o2 - o1) * r * math.cos((a1 + a2) / 2 * r); y = (a2 - a1) * r
        return math.hypot(x, y) * 6371
    return min(km(lat, lon, a, o) for a, o in RING_PUNTEN)


def buitenringer(arts, vandaag):
    """/rubriek/buitenringer/: de lichte landingspagina van de reeks, met de kilometerteller."""
    arts = sorted(arts, key=lambda a: (a["datum"], a.get("tijd", "")), reverse=True)
    for a in arts:
        p = a.get("plek")
        a["_km"] = round(km_buiten_ring(p["lat"], p["lon"])) if p else None
    gemeten = [a for a in arts if a["_km"] is not None]
    totaal = sum(a["_km"] for a in gemeten)
    verst = max(gemeten, key=lambda a: a["_km"]) if gemeten else None
    n = len(arts)
    zondag = vandaag + datetime.timedelta(days=(6 - vandaag.weekday()) % 7 or 7)
    plek = lambda a: (f"{esc(a['plek']['naam'])} · {a['_km']} km buiten de ring" if a["_km"] is not None else "Ergens buiten de ring")
    l = arts[0]
    delen = [f"""<section class="br-laatst">
  <div class="tb-sec"><span class="tb-label">Laatste aflevering</span><span class="meta">{nl_datum(datetime.date.fromisoformat(l['datum']), True)}</span></div>
  <div class="tb-laatst-in">
    <a class="tb-foto" href="{url_van(l)}">{img(l, "(max-width:820px) 100vw, 520px", 'loading="lazy" decoding="async"')}</a>
    <div>
      <p class="br-plek">{plek(l)}</p>
      <a href="{url_van(l)}"><h2 class="h br-t">{esc(l['titel'])}</h2></a>
      <p class="br-lede">{esc(l['lede'])}</p>
      <a class="br-lees" href="{url_van(l)}">Lees het bericht</a>
    </div>
  </div>
</section>"""]
    if n > 1:
        delen.append("<section><div class='tb-sec'><span class='tb-label'>Alle afleveringen</span><span class='meta'>Van dichtbij tot ver weg</span></div><ul class='br-lijst'>" + "".join(
            f"""<li><a class="br-img" href="{url_van(a)}">{img(a, "160px", 'loading="lazy" decoding="async"')}</a><div><p class="br-plek">{plek(a)}</p>
  <a class="br-lt" href="{url_van(a)}">{esc(a['titel'])}</a><span class="meta">{nl_datum(datetime.date.fromisoformat(a['datum']))}</span></div></li>""" for a in arts[1:]) + "</ul></section>")
    delen.append(f"""<section class="br-volgende"><div class="tb-sec"><span class="tb-label">Volgende aflevering</span><span class="meta">Elke zondag om 11:00</span></div>
<p class="br-v h">{nl_datum(zondag, True)}, 11:00. Bestemming: wat Nederland dan bezighoudt. In elk geval niet hier.</p>
<p class="br-tip">Moet de Buitenringer ergens heen? <a id="brt" href="/over/#contact">Tip een bestemming</a>, dan stapt hij met tegenzin op de trein.</p></section>
<script>(function(){{var a=document.getElementById("brt"),e="hallo"+"@"+["ringvrees","nl"].join(".");a.href="mai"+"lto:"+e+"?subject=Tip%20voor%20de%20Buitenringer";}})();</script>""")
    info = RUBRIEKEN.get("Buitenringer", {})
    d = ROOT / "rubriek" / "buitenringer"; d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(kop("De Buitenringer: groot nieuws van buiten, bekeken van binnen | Ringvrees",
        info.get("omschrijving", "De Buitenringer: elke zondag het grote Nederlandse nieuws, satirisch bekeken door onze correspondent buiten de Amsterdamse ring."),
        "/rubriek/buitenringer/", l["beeld"]) + balk(vandaag) + f"""
<section class="br-kop"><div class="wrap">
  <span class="tb-label br-merk">De Buitenringer</span>
  <h1 class="h">Hij gaat de ring uit, zodat u dat niet hoeft.</h1>
  <p class="br-intro">{esc(info.get("intro", ""))}</p>
  <dl class="br-teller"><div><dt class="h">{totaal}</dt><dd>km buiten de ring</dd></div><div><dt class="h">{n}</dt><dd>{'aflevering' if n == 1 else 'afleveringen'}</dd></div><div><dt class="h">{esc(verst['plek']['naam']) if verst else '–'}</dt><dd>verste plek tot nu toe</dd></div></dl>
</div></section>
<main class="wrap br">{''.join(delen)}</main>""" + band("Liever ook nooit de ring uit?<br>Volg het nieuws waar je het al leest.") + VOET, encoding="utf-8")


KOMMA_EN = re.compile(r"[,;]\s+en\b|\ben\s*,", re.I)


def komma_check(alle):
    """Huisregel: nooit een komma voor of na 'en'. Een overtreding is een FOUT: de bouw stopt voordat er iets geschreven is."""
    fouten = []
    def tekst(x):
        if isinstance(x, str): yield x
        elif isinstance(x, dict):
            for v in x.values(): yield from tekst(v)
        elif isinstance(x, list):
            for v in x: yield from tekst(v)
    for a in alle:
        for veld in ("titel", "lede", "seo_titel", "seo_beschrijving", "beeld_alt", "doorstuur", "blokken"):
            for t in tekst(a.get(veld, "")):
                schoon = re.sub(r"<[^>]+>", "", t)
                for m in KOMMA_EN.finditer(schoon):
                    fouten.append(f"{a['slug']}: ...{schoon[max(0, m.start()-40):m.end()+25]}...")
    if fouten:
        print("FOUT: komma voor of na 'en' gevonden. Herschrijf deze zinnen in het artikel:")
        for f in fouten: print("  -", f)
        _sys.exit(1)


VANAF = "2026-12-13"  # eisen die niet met terugwerkende kracht gelden (oudere artikelen worden apart aangevuld)


def controle(alle):
    """Alle harde eisen, vóór er iets geschreven wordt. Eén FOUT = de bouw stopt en er gaat niets half live."""
    fout = []
    rub = json.loads((ROOT / "_bron" / "rubrieken.json").read_text(encoding="utf-8"))
    for a in alle:
        s = a.get("slug", "?")
        if a.get("type") not in ("nieuws", "tijdloos"):
            fout.append(f"{s}: type moet 'nieuws' of 'tijdloos' zijn")
        if a.get("tijd") and not re.fullmatch(r"\d\d:\d\d", a["tijd"]):
            fout.append(f"{s}: tijd moet de vorm UU:MM hebben")
        if a.get("rubriek") not in rub:
            fout.append(f"{s}: rubriek '{a.get('rubriek')}' staat niet in _bron/rubrieken.json (voeg hem toe met intro en omschrijving)")
        if a.get("beeld_focus") is not None:
            f = a["beeld_focus"]
            if not (isinstance(f, list) and len(f) == 2 and all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in f)):
                fout.append(f"{s}: beeld_focus moet [x, y] zijn met getallen tussen 0 en 1")
        if a.get("datum", "") >= VANAF:
            b = a.get("bronnen")
            if not (isinstance(b, list) and b and all(isinstance(x, dict) and x.get("naam") and x.get("url") for x in b)):
                fout.append(f"{s}: veld 'bronnen' ontbreekt of is leeg (lijst met naam en url, hoofdbron eerst)")
            if len(a.get("titel", "")) > 100:
                fout.append(f"{s}: kop is {len(a['titel'])} tekens, maximaal 100")
    if fout:
        print("FOUT: de bouw stopt, er is niets geschreven:")
        for f in fout: print("  -", f)
        _sys.exit(1)


def nieuws_sitemap(alle):
    """Google News-sitemap: alleen nieuwsartikelen van de laatste 2 dagen (max 1000)."""
    nu = datetime.datetime.now(ZoneInfo("Europe/Amsterdam"))
    regels = []
    for a in alle:
        if a.get("type") == "tijdloos":
            continue
        pub = datetime.datetime.fromisoformat(f"{a['datum']}T{a.get('tijd') or '12:00'}").replace(tzinfo=ZoneInfo("Europe/Amsterdam"))
        if pub > nu or nu - pub > datetime.timedelta(days=2):
            continue
        regels.append(f"  <url><loc>{SITE}{url_van(a)}</loc><news:news><news:publication><news:name>Ringvrees</news:name>"
                      f"<news:language>nl</news:language></news:publication><news:publication_date>{pub.isoformat()}</news:publication_date>"
                      f"<news:title>{esc(a['titel'])}</news:title></news:news></url>\n")
    (ROOT / "news-sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n' + "".join(regels[:1000]) + "</urlset>\n", encoding="utf-8")


def main():
    vandaag = datetime.date.today()
    alle = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "_bron/artikelen").glob("*.json"))]
    wacht = [a["slug"] for a in alle if a.get("ingepland")]
    if wacht:
        print("ingepland, nog niet zichtbaar:", ", ".join(wacht))
        for slug in wacht:  # een eerder gebouwde pagina van een ingepland artikel ook weghalen
            import shutil; shutil.rmtree(ROOT / "nieuws" / slug, ignore_errors=True)
    alle = [a for a in alle if not a.get("ingepland")]
    import sys; sys.path.insert(0, str(ROOT / "_bron")); import beeld
    for a in alle:
        beeld.maak(a["slug"], a.get("beeld_bron", "").startswith("Foto"), a.get("beeld_focus"))
    for a in alle:
        for veld in ("slug", "datum", "type", "rubriek", "titel", "lede", "beeld", "beeld_alt", "blokken"):
            assert veld in a, f"{a.get('slug')}: veld {veld} ontbreekt"
        assert (ROOT / a["beeld"].lstrip("/")).exists(), f"{a['slug']}: beeld {a['beeld']} bestaat niet"
    controle(alle)
    komma_check(alle)
    dubbele_kopfotos(alle)
    try:
        DEEL.maak_alle(alle)
    except Exception as fout:
        print("deelbeeld overgeslagen:", fout)
    alle.sort(key=lambda a: (a["datum"], a.get("tijd", "17:00")), reverse=True)
    (ROOT / "index.html").write_text(home(alle, vandaag), encoding="utf-8")
    for a in alle:
        d = ROOT / "nieuws" / a["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(artikel_pagina(a, alle, vandaag), encoding="utf-8")
    extra = archief(alle, vandaag) + rubrieken(alle, vandaag) + telbureau(alle, vandaag) + over(vandaag) + test_pagina(vandaag) + afstand_pagina(vandaag) + weer_pagina(vandaag)
    beelden = {url_van(a): [a["beeld"]] for a in alle}
    beelden["/"] = [a["beeld"] for a in alle[:10]]
    pagina_404(vandaag)
    pagina_offline(vandaag)
    feed(alle)
    datums = eerlijke_datum(["/"] + extra, vandaag)
    urls = [(u, datums.get(u, vandaag.isoformat())) for u in ["/"] + extra] + [(url_van(a), a["datum"]) for a in alle]
    img = lambda u: "".join(f"<image:image><image:loc>{SITE}{b}</image:loc></image:image>" for b in beelden.get(u, []))
    sm = "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{m}</lastmod>{img(u)}</url>\n" for u, m in urls)
    (ROOT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n{sm}</urlset>\n', encoding="utf-8")
    nieuws_sitemap(alle)
    print(f"gebouwd: {len(alle)} artikelen")


if __name__ == "__main__":
    main()
