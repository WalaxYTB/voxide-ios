#!/usr/bin/env python3
"""
VOXIDE — remplit App Store Connect automatiquement (API officielle d'Apple).

  python3 store/asc_setup.py            -> fiche (5 langues), captures, catégories, prix, achats intégrés
  python3 store/asc_setup.py --submit   -> + rattache le dernier build et envoie à la révision d'Apple

Clé API : variables APP_STORE_CONNECT_ISSUER_ID / APP_STORE_CONNECT_KEY_IDENTIFIER /
APP_STORE_CONNECT_PRIVATE_KEY (Codemagic les fournit avec « integrations: app_store_connect »).
Chaque étape est indépendante : si une étape échoue, le script continue et l'indique à la fin.
"""
import hashlib, json, os, sys, time
import jwt, requests

ROOT = os.path.dirname(os.path.abspath(__file__))
META = json.load(open(os.path.join(ROOT, "metadata.json"), encoding="utf-8"))
API = "https://api.appstoreconnect.apple.com"
ISS = os.environ.get("APP_STORE_CONNECT_ISSUER_ID") or os.environ.get("ASC_ISSUER_ID")
KID = os.environ.get("APP_STORE_CONNECT_KEY_IDENTIFIER") or os.environ.get("ASC_KEY_ID")
def _clean_key(raw):
    """Remet la clé .p8 en format PEM propre, peu importe comment elle a été collée."""
    import base64, re
    if not raw:
        return raw
    k = raw.strip().strip('"').strip("'")
    # Codemagic peut donner une référence plutôt que la clé : @env:NOM ou @file:chemin
    if k.startswith("@env:"):
        print("Clé fournie via @env:", flush=True)
        return _clean_key(os.environ.get(k[5:], ""))
    if k.startswith("@file:"):
        print("Clé fournie via @file:", flush=True)
        k = k[6:]
    if os.path.isfile(os.path.expanduser(k)):
        k = os.path.expanduser(k)
    if os.path.isfile(k):
        k = open(k).read()
    k = k.replace("\\n", "\n").replace("\r", "")
    body = re.sub(r"-----(BEGIN|END)[A-Z ]*-----", "", k)
    body = re.sub(r"[^A-Za-z0-9+/=]", "", body)
    if not k.lstrip().startswith("-----") and body:
        try:
            dec = base64.b64decode(body + "=" * (-len(body) % 4)).decode()
            if "BEGIN" in dec:
                return _clean_key(dec)
        except Exception:
            pass
    lines = [body[i:i + 64] for i in range(0, len(body), 64)]
    return "-----BEGIN PRIVATE KEY-----\n" + "\n".join(lines) + "\n-----END PRIVATE KEY-----\n"


RAWK = os.environ.get("ASC_PRIVATE_KEY") or os.environ.get("APP_STORE_CONNECT_PRIVATE_KEY") or ""
print("Forme de la clé reçue : " + ("@env" if RAWK.startswith("@env:") else "@file" if RAWK.startswith("@file:")
      else "PEM" if "BEGIN" in RAWK else "fichier" if os.path.isfile(RAWK.strip()) else "autre") + f" ({len(RAWK)} car.)", flush=True)
PK = _clean_key(RAWK)
if KID and (not PK or len(PK) < 200):
    import glob
    for f in glob.glob(os.path.expanduser("~/private_keys/AuthKey_*.p8")) + glob.glob(os.path.expanduser("~/.appstoreconnect/private_keys/*.p8")):
        print("Clé lue depuis " + os.path.basename(f), flush=True)
        PK = open(f).read(); break
print(f"Clé API : Issuer {'OK' if ISS else 'MANQUANT'} · Key ID {'OK' if KID else 'MANQUANT'} · "
      f"clé privée {len(PK or '')} caractères", flush=True)
SUBMIT = "--submit" in sys.argv
REPORT = []


def log(ok, msg):
    REPORT.append(("OK " if ok else "À FAIRE ") + msg)
    print(("✅ " if ok else "⚠️  ") + msg, flush=True)


def token():
    now = int(time.time())
    return jwt.encode({"iss": ISS, "iat": now, "exp": now + 1100, "aud": "appstoreconnect-v1"},
                      PK, algorithm="ES256", headers={"kid": KID, "typ": "JWT"})


def call(method, path, body=None, params=None, ok=(200, 201, 204)):
    url = path if path.startswith("http") else API + path
    for attempt in range(3):
        r = requests.request(method, url, params=params, json=body,
                             headers={"Authorization": "Bearer " + token(), "Content-Type": "application/json"}, timeout=60)
        if r.status_code == 429:
            time.sleep(5 * (attempt + 1)); continue
        break
    if r.status_code not in ok:
        try:
            errs = r.json().get("errors", [])
            detail = " | ".join(f"{e.get('title')}: {e.get('detail')}" for e in errs)
        except Exception:
            detail = r.text[:300]
        raise RuntimeError(f"{method} {path} -> {r.status_code} {detail}")
    return r.json() if r.text else {}


def get_all(path, params=None):
    out, url, p = [], path, dict(params or {})
    p.setdefault("limit", 200)
    while url:
        j = call("GET", url, params=p)
        out += j.get("data", [])
        url, p = (j.get("links") or {}).get("next"), None
    return out


def step(name):
    def deco(fn):
        def run(*a, **k):
            try:
                return fn(*a, **k)
            except Exception as e:
                log(False, f"{name} — {e}")
        return run
    return deco


def upload_asset(create_path, typ, rel_name, rel_type, rel_id, filepath):
    data = open(filepath, "rb").read()
    j = call("POST", create_path, {"data": {"type": typ,
             "attributes": {"fileName": os.path.basename(filepath), "fileSize": len(data)},
             "relationships": {rel_name: {"data": {"type": rel_type, "id": rel_id}}}}})
    oid, ops = j["data"]["id"], j["data"]["attributes"]["uploadOperations"]
    for op in ops:
        headers = {h["name"]: h["value"] for h in op.get("requestHeaders", [])}
        chunk = data[op["offset"]: op["offset"] + op["length"]]
        rr = requests.request(op["method"], op["url"], headers=headers, data=chunk, timeout=120)
        if rr.status_code >= 300:
            raise RuntimeError(f"upload {filepath} -> {rr.status_code}")
    call("PATCH", f"{create_path}/{oid}", {"data": {"type": typ, "id": oid,
         "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(data).hexdigest()}}})
    return oid


def trim_keywords(k):
    out = ""
    for w in k.split(","):
        nxt = (out + "," + w) if out else w
        if len(nxt) > 100:
            break
        out = nxt
    return out


# ------------------------------------------------------------------ app
def find_app():
    apps = call("GET", "/v1/apps", params={"filter[bundleId]": META["bundle_id"]})["data"]
    if not apps:
        raise SystemExit("❌ App introuvable : crée d'abord l'app dans App Store Connect (bundle " + META["bundle_id"] + ").")
    return apps[0]["id"]


@step("Catégories et infos de l'app")
def app_info(app_id):
    infos = call("GET", f"/v1/apps/{app_id}/appInfos")["data"]
    info = next((i for i in infos if i["attributes"].get("appStoreState") not in ("READY_FOR_SALE", "REPLACED_WITH_NEW_INFO")), infos[0])
    iid = info["id"]
    c = META["categories"]
    full = {"primaryCategory": c["primary"], "primarySubcategoryOne": c["sub1"], "primarySubcategoryTwo": c["sub2"]}
    tries = [full, {k: full[k] for k in ("primaryCategory", "primarySubcategoryOne")}, {"primaryCategory": c["primary"]}]
    err = None
    for rel in tries:
        try:
            call("PATCH", f"/v1/appInfos/{iid}", {"data": {"type": "appInfos", "id": iid, "relationships":
                 {k: {"data": {"type": "appCategories", "id": v}} for k, v in rel.items()}}})
            log(True, "Catégories : " + " › ".join(rel.values())); err = None; break
        except Exception as e:
            err = e
    if err:
        log(False, f"Catégories (mets Jeux › Action à la main dans « Informations sur l'app ») — {err}")
    locs = {l["attributes"]["locale"]: l for l in call("GET", f"/v1/appInfos/{iid}/appInfoLocalizations")["data"]}
    name = next(iter(locs.values()))["attributes"].get("name") or "VOXIDE"
    for loc, t in META["locales"].items():
        attrs = {"subtitle": t["subtitle"], "privacyPolicyUrl": META["privacy_url"]}
        try:
            if loc in locs:
                call("PATCH", f"/v1/appInfoLocalizations/{locs[loc]['id']}", {"data": {"type": "appInfoLocalizations", "id": locs[loc]["id"], "attributes": attrs}})
            else:
                last = None
                for nm in t.get("names", []) + [name]:
                    try:
                        a2 = dict(attrs, locale=loc, name=nm)
                        call("POST", "/v1/appInfoLocalizations", {"data": {"type": "appInfoLocalizations", "attributes": a2,
                             "relationships": {"appInfo": {"data": {"type": "appInfos", "id": iid}}}}})
                        last = None; break
                    except Exception as e:
                        last = e
                if last:
                    raise last
            log(True, f"Nom/sous-titre/confidentialité ({loc})")
        except Exception as e:
            log(False, f"Infos {loc} — {e}")
    return iid


def find_version(app_id):
    vs = call("GET", f"/v1/apps/{app_id}/appStoreVersions", params={"filter[platform]": "IOS", "limit": 20})["data"]
    editable = [v for v in vs if v["attributes"]["appStoreState"] in
                ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED", "INVALID_BINARY")]
    if not editable:
        raise RuntimeError("aucune version modifiable (1.0 en préparation) trouvée")
    return editable[0]["id"]


@step("Version 1.0 (copyright, sortie)")
def version_attrs(vid):
    call("PATCH", f"/v1/appStoreVersions/{vid}", {"data": {"type": "appStoreVersions", "id": vid,
         "attributes": {"copyright": META["copyright"], "releaseType": "AFTER_APPROVAL"}}})
    log(True, "Copyright + sortie automatique après approbation")
    try:   # le numéro de version de la fiche doit être celui du build (celui du jeu, ex. 3.75.63)
        v = open(os.path.join(ROOT, "..", "version.txt")).read().strip()
        if v:
            call("PATCH", f"/v1/appStoreVersions/{vid}", {"data": {"type": "appStoreVersions", "id": vid, "attributes": {"versionString": v}}})
            log(True, "Numéro de version de la fiche : " + v)
    except Exception as e:
        log(False, f"Numéro de version (mets celui du build à la main) — {e}")


@step("Textes de la fiche")
def version_texts(vid):
    locs = {l["attributes"]["locale"]: l["id"] for l in call("GET", f"/v1/appStoreVersions/{vid}/appStoreVersionLocalizations")["data"]}
    for loc, t in META["locales"].items():
        attrs = {"description": t["description"], "keywords": trim_keywords(t["keywords"]),
                 "promotionalText": t["promotional"], "supportUrl": META["support_url"]}
        try:
            if loc in locs:
                call("PATCH", f"/v1/appStoreVersionLocalizations/{locs[loc]}", {"data": {"type": "appStoreVersionLocalizations", "id": locs[loc], "attributes": attrs}})
            else:
                attrs["locale"] = loc
                j = call("POST", "/v1/appStoreVersionLocalizations", {"data": {"type": "appStoreVersionLocalizations", "attributes": attrs,
                         "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": vid}}}}})
                locs[loc] = j["data"]["id"]
            log(True, f"Description, mots-clés, texte promo ({loc})")
        except Exception as e:
            log(False, f"Textes {loc} — {e}")
    return locs


@step("Captures d'écran")
def screenshots(locs):
    for loc, lid in (locs or {}).items():
        folder = os.path.join(ROOT, "screenshots", META["screenshot_dir"].get(loc, "fr"))
        if not os.path.isdir(folder):
            continue
        try:
            sets = call("GET", f"/v1/appStoreVersionLocalizations/{lid}/appScreenshotSets")["data"]
            s67 = next((s for s in sets if s["attributes"]["screenshotDisplayType"] == "APP_IPHONE_67"), None)
            if s67:
                existing = call("GET", f"/v1/appScreenshotSets/{s67['id']}/appScreenshots")["data"]
                if existing:
                    log(True, f"Captures déjà présentes ({loc})"); continue
                sid = s67["id"]
            else:
                sid = call("POST", "/v1/appScreenshotSets", {"data": {"type": "appScreenshotSets",
                           "attributes": {"screenshotDisplayType": "APP_IPHONE_67"},
                           "relationships": {"appStoreVersionLocalization": {"data": {"type": "appStoreVersionLocalizations", "id": lid}}}}})["data"]["id"]
            for f in sorted(os.listdir(folder)):
                if f.lower().endswith((".png", ".jpg", ".jpeg")):
                    upload_asset("/v1/appScreenshots", "appScreenshots", "appScreenshotSet", "appScreenshotSets", sid, os.path.join(folder, f))
            log(True, f"Captures envoyées ({loc})")
        except Exception as e:
            log(False, f"Captures {loc} — {e}")


@step("Prix de l'app (gratuit)")
def app_price(app_id):
    pts = get_all(f"/v1/apps/{app_id}/appPricePoints", {"filter[territory]": "USA"})
    free = next(p for p in pts if float(p["attributes"]["customerPrice"]) == 0.0)
    call("POST", "/v1/appPriceSchedules", {"data": {"type": "appPriceSchedules", "relationships": {
        "app": {"data": {"type": "apps", "id": app_id}},
        "baseTerritory": {"data": {"type": "territories", "id": "USA"}},
        "manualPrices": {"data": [{"type": "appPrices", "id": "${price1}"}]}}},
        "included": [{"type": "appPrices", "id": "${price1}", "attributes": {"startDate": None},
                      "relationships": {"appPricePoint": {"data": {"type": "appPricePoints", "id": free["id"]}}}}]})
    log(True, "Prix : gratuit")


@step("Disponibilité de l'app (tous les pays)")
def app_availability(app_id, territories, off=()):
    inc, refs = [], []
    for i, t in enumerate(list(territories) + list(off)):
        lid = "${t%d}" % i
        refs.append({"type": "territoryAvailabilities", "id": lid})
        inc.append({"type": "territoryAvailabilities", "id": lid, "attributes": {"available": t not in off},
                    "relationships": {"territory": {"data": {"type": "territories", "id": t}}}})
    call("POST", "/v2/appAvailabilities", {"data": {"type": "appAvailabilities", "attributes": {"availableInNewTerritories": not META.get("exclude_eu")},
         "relationships": {"app": {"data": {"type": "apps", "id": app_id}}, "territoryAvailabilities": {"data": refs}}}, "included": inc})
    log(True, f"Disponible dans {len(territories)} pays")


# ------------------------------------------------------------------ in-app purchases
def iap_review_shot():
    p = os.path.join(ROOT, "iap_review.jpg")
    return p if os.path.exists(p) else None


@step("Achats intégrés")
def iaps(app_id, territories):
    existing = {i["attributes"]["productId"]: i["id"] for i in get_all(f"/v1/apps/{app_id}/inAppPurchasesV2")}
    ids = []
    for it in META["iaps"]:
        pid = it["product_id"]
        try:
            if pid in existing:
                iid = existing[pid]
            else:
                iid = call("POST", "/v2/inAppPurchases", {"data": {"type": "inAppPurchases", "attributes": {
                    "name": it["ref"], "productId": pid, "inAppPurchaseType": it["type"], "familySharable": False,
                    "reviewNote": META["review_notes"][:4000]},
                    "relationships": {"app": {"data": {"type": "apps", "id": app_id}}}}})["data"]["id"]
            ids.append(iid)
            # localisations
            have = {l["attributes"]["locale"] for l in call("GET", f"/v2/inAppPurchases/{iid}/inAppPurchaseLocalizations")["data"]}
            for loc, key in (("fr-CA", "fr"), ("en-US", "en")):
                if loc not in have:
                    call("POST", "/v1/inAppPurchaseLocalizations", {"data": {"type": "inAppPurchaseLocalizations",
                         "attributes": {"locale": loc, "name": it[key][0][:30], "description": it[key][1][:45]},
                         "relationships": {"inAppPurchaseV2": {"data": {"type": "inAppPurchases", "id": iid}}}}})
            # prix
            try:
                pts = get_all(f"/v2/inAppPurchases/{iid}/pricePoints", {"filter[territory]": "USA"})
                pp = next(p for p in pts if abs(float(p["attributes"]["customerPrice"]) - float(it["price"])) < 0.001)
                call("POST", "/v1/inAppPurchasePriceSchedules", {"data": {"type": "inAppPurchasePriceSchedules", "relationships": {
                    "inAppPurchase": {"data": {"type": "inAppPurchases", "id": iid}},
                    "baseTerritory": {"data": {"type": "territories", "id": "USA"}},
                    "manualPrices": {"data": [{"type": "inAppPurchasePrices", "id": "${price1}"}]}}},
                    "included": [{"type": "inAppPurchasePrices", "id": "${price1}", "attributes": {"startDate": None},
                                  "relationships": {"inAppPurchasePricePoint": {"data": {"type": "inAppPurchasePricePoints", "id": pp["id"]}}}}]})
            except Exception as e:
                if "409" not in str(e):
                    raise
            # disponibilité
            try:
                call("POST", "/v1/inAppPurchaseAvailabilities", {"data": {"type": "inAppPurchaseAvailabilities",
                     "attributes": {"availableInNewTerritories": True},
                     "relationships": {"inAppPurchase": {"data": {"type": "inAppPurchases", "id": iid}},
                                       "availableTerritories": {"data": [{"type": "territories", "id": t} for t in territories]}}}})
            except Exception as e:
                if "409" not in str(e):
                    raise
            # capture pour la révision
            shot = iap_review_shot()
            if shot:
                try:
                    cur = call("GET", f"/v2/inAppPurchases/{iid}/appStoreReviewScreenshot").get("data")
                except Exception:
                    cur = None
                if not cur:
                    upload_asset("/v1/inAppPurchaseAppStoreReviewScreenshots", "inAppPurchaseAppStoreReviewScreenshots",
                                 "inAppPurchaseV2", "inAppPurchases", iid, shot)
            log(True, f"Achat intégré {pid} ({it['price']} $ US)")
        except Exception as e:
            log(False, f"Achat intégré {pid} — {e}")
    return ids


@step("Coordonnées pour Apple (révision)")
def review_details(vid):
    email = os.environ.get("REVIEW_EMAIL") or META.get("review_email")
    phone = os.environ.get("REVIEW_PHONE") or META.get("review_phone")
    attrs = {"contactFirstName": "Cédrik", "contactLastName": "Roy", "notes": META["review_notes"][:4000], "demoAccountRequired": False}
    if email: attrs["contactEmail"] = email
    if phone: attrs["contactPhone"] = phone
    cur = None
    try:
        cur = call("GET", f"/v1/appStoreVersions/{vid}/appStoreReviewDetail").get("data")
    except Exception:
        pass
    if cur:
        call("PATCH", f"/v1/appStoreReviewDetails/{cur['id']}", {"data": {"type": "appStoreReviewDetails", "id": cur["id"], "attributes": attrs}})
    else:
        call("POST", "/v1/appStoreReviewDetails", {"data": {"type": "appStoreReviewDetails", "attributes": attrs,
             "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": vid}}}}})
    log(bool(email and phone), "Notes pour Apple" + ("" if email and phone else " — ajoute REVIEW_EMAIL et REVIEW_PHONE dans Codemagic (ou tape-les dans App Store Connect)"))


@step("Classification par âge")
def age_rating(iid):
    d = call("GET", f"/v1/appInfos/{iid}/ageRatingDeclaration")["data"]
    attrs = {k: "NONE" for k in ["alcoholTobaccoOrDrugUseOrReferences", "contests", "gamblingSimulated", "horrorOrFearThemes",
             "matureOrSuggestiveThemes", "medicalOrTreatmentInformation", "profanityOrCrudeHumor", "sexualContentGraphicAndNudity",
             "sexualContentOrNudity", "violenceCartoonOrFantasy", "violenceRealistic", "violenceRealisticProlongedGraphicOrSadistic"]
             if k in d["attributes"]}
    for k in ("gambling", "unrestrictedWebAccess"):
        if k in d["attributes"]:
            attrs[k] = False
    if "lootBox" in d["attributes"]:
        attrs["lootBox"] = True
    # Questions ajoutées par Apple en 2025-2026 : toujours obligatoires
    attrs.update({"socialMedia": False, "ageAssurance": False, "messagingAndChat": False, "healthOrWellnessTopics": False,
                  "advertising": False, "parentalControls": False, "userGeneratedContent": False,
                  "gunsOrOtherWeapons": "NONE"})
    for k, v in META.get("age", {}).items():
        attrs[k] = v
    try:
        call("PATCH", f"/v1/ageRatingDeclarations/{d['id']}", {"data": {"type": "ageRatingDeclarations", "id": d["id"], "attributes": attrs}})
    except Exception as e:
        print("Âge, 1er essai : " + str(e)[:600], flush=True)
        for k in list(META.get("age", {})):
            if k != "violenceCartoonOrFantasy":
                attrs.pop(k, None)
        call("PATCH", f"/v1/ageRatingDeclarations/{d['id']}", {"data": {"type": "ageRatingDeclarations", "id": d["id"], "attributes": attrs}})
    log(True, "Classification par âge remplie (à vérifier d'un coup d'œil : violence de dessin animé, armes, discussion)")


# ------------------------------------------------------------------ submission
@step("Envoi à la révision d'Apple")
def submit(app_id, vid, iap_ids):
    builds = call("GET", "/v1/builds", params={"filter[app]": app_id, "sort": "-uploadedDate", "limit": 5,
                                                "filter[processingState]": "VALID"})["data"]
    if not builds:
        raise RuntimeError("aucun build prêt : lance d'abord le workflow 1 et attends le courriel d'Apple")
    bid = builds[0]["id"]
    call("PATCH", f"/v1/appStoreVersions/{vid}/relationships/build", {"data": {"type": "builds", "id": bid}})
    log(True, f"Build {builds[0]['attributes'].get('version')} rattaché à la version 1.0")
    for iid in iap_ids or []:
        try:
            call("POST", "/v1/inAppPurchaseSubmissions", {"data": {"type": "inAppPurchaseSubmissions",
                 "relationships": {"inAppPurchaseV2": {"data": {"type": "inAppPurchases", "id": iid}}}}})
        except Exception as e:
            if "409" not in str(e):
                log(False, f"Soumission achat {iid} — {e}")
    # Une soumission déjà ouverte (refusée « problèmes non résolus », ou prête) est REPRISE :
    # Apple n'accepte qu'une soumission ouverte à la fois (refus de la 3.77.1 : plantage iOS 27, scènes UIKit).
    rs = None
    try:
        open_rs = call("GET", "/v1/reviewSubmissions", params={"filter[app]": app_id, "filter[platform]": "IOS",
                       "filter[state]": "UNRESOLVED_ISSUES,READY_FOR_REVIEW", "limit": 5})["data"]
        if open_rs:
            rs = open_rs[0]["id"]
            log(True, f"Soumission déjà ouverte reprise ({open_rs[0]['attributes'].get('state')})")
    except Exception as e:
        log(False, f"Recherche d'une soumission ouverte — {e}")
    if not rs:
        rs = call("POST", "/v1/reviewSubmissions", {"data": {"type": "reviewSubmissions", "attributes": {"platform": "IOS"},
                  "relationships": {"app": {"data": {"type": "apps", "id": app_id}}}}})["data"]["id"]
    try:
        call("POST", "/v1/reviewSubmissionItems", {"data": {"type": "reviewSubmissionItems", "relationships": {
            "reviewSubmission": {"data": {"type": "reviewSubmissions", "id": rs}},
            "appStoreVersion": {"data": {"type": "appStoreVersions", "id": vid}}}}})
    except Exception as e:
        if "409" not in str(e):
            raise
        log(True, "La version est déjà dans la soumission")
    call("PATCH", f"/v1/reviewSubmissions/{rs}", {"data": {"type": "reviewSubmissions", "id": rs, "attributes": {"submitted": True}}})
    log(True, "VOXIDE est envoyé à Apple pour révision !")


def main():
    if not (ISS and KID and PK):
        raise SystemExit("❌ Clé API App Store Connect manquante (voir le guide, étape 5).")
    app_id = find_app()
    print(f"App trouvée : {app_id}\n", flush=True)
    iid = app_info(app_id)
    if not iid:
        try:
            infos = call("GET", f"/v1/apps/{app_id}/appInfos")["data"]
            iid = next((i for i in infos if i["attributes"].get("appStoreState") not in ("READY_FOR_SALE", "REPLACED_WITH_NEW_INFO")), infos[0])["id"]
        except Exception:
            iid = None
    territories, off = [], []
    EU = {"AUT","BEL","BGR","HRV","CYP","CZE","DNK","EST","FIN","FRA","DEU","GRC","HUN","IRL","ITA","LVA","LTU","LUX","MLT","NLD","POL","PRT","ROU","SVK","SVN","ESP","SWE"}
    try:
        territories = [t["id"] for t in get_all("/v1/territories")]
        # Chine continentale : licence de jeu obligatoire (ISBN), donc exclue
        NO = {"CHN"} | (EU if META.get("exclude_eu") else set())
        off = [t for t in territories if t in NO]
        territories = [t for t in territories if t not in NO]
        log(True, "Chine continentale exclue (licence de jeu chinoise requise)")
        if META.get("exclude_eu"):
            log(True, "Union européenne exclue pour l'instant (statut de commerçant à faire plus tard)")
    except Exception as e:
        log(False, f"Liste des pays — {e}")
    vid = None
    try:
        vid = find_version(app_id)
    except Exception as e:
        log(False, f"Version 1.0 — {e}")
    if vid:
        version_attrs(vid)
        locs = version_texts(vid)
        screenshots(locs)
        review_details(vid)
    app_price(app_id)
    if territories:
        app_availability(app_id, territories, off)
    if iid:
        age_rating(iid)
    ids = iaps(app_id, territories) if META.get("iap_enabled", True) else []
    if not META.get("iap_enabled", True):
        log(True, "Achats intégrés désactivés dans cette version (pubs seulement)")
    if SUBMIT and vid:
        submit(app_id, vid, ids)
    print("\n================ RÉSUMÉ ================")
    for line in REPORT:
        print(line)
    todo = [l for l in REPORT if l.startswith("À FAIRE")]
    print("\nIl reste toujours à faire à la main (Apple ne permet pas de l'automatiser) :")
    print("  • App Privacy (confidentialité) : voir le guide, étape 9")
    if todo:
        print(f"  • {len(todo)} élément(s) ci-dessus marqué(s) À FAIRE")


if __name__ == "__main__":
    main()
