from typing import Optional, List
from fastapi import FastAPI, HTTPException, Query, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from datetime import datetime
import hashlib
import hmac
import time
import secrets
import random
import string
import json
import os
import re
import uvicorn
app = FastAPI(title="Справочник (OPDAAR)")
doroga_k_programme = os.path.dirname(os.path.abspath(__file__))
class Hranilishe:
    def __init__(self, nazvanie_file_hranilishe):
        self.nazvanie_file_hranilishe = os.path.join(doroga_k_programme, nazvanie_file_hranilishe)
    def zagryzka(self):
        first_structure_hranil = {"users": [], "contacts": {}, "hist": [], "next_id": 1, "used_tokens": []}
        if not os.path.exists(self.nazvanie_file_hranilishe):
            return first_structure_hranil
        try:
            with open(self.nazvanie_file_hranilishe, "r", encoding="utf-8") as open_file:
                soderzhimoe = open_file.read().strip()
                if not soderzhimoe:
                    return first_structure_hranil
                dan_dlya_servera = json.loads(soderzhimoe)
                if "users" not in dan_dlya_servera: dan_dlya_servera["users"] = []
                if "contacts" not in dan_dlya_servera: dan_dlya_servera["contacts"] = {}
                if "hist" not in dan_dlya_servera: dan_dlya_servera["hist"] = []
                if "next_id" not in dan_dlya_servera: dan_dlya_servera["next_id"] = 1
                if "used_tokens" not in dan_dlya_servera: dan_dlya_servera["used_tokens"] = []
                return dan_dlya_servera
        except Exception:
            return first_structure_hranil
    def sohran(self, dan_dlya_servera):
        with open(self.nazvanie_file_hranilishe, "w", encoding="utf-8") as open_file:
            json.dump(dan_dlya_servera, open_file, ensure_ascii=False, indent=4)
obekt_s_hranilishem = Hranilishe("db.json")


class Podpis:
    srok_minut = 5
    def sverka(self, dan_zapros, vremya_form_zapros, secret_keys_user):
        stroka_hash = json.dumps([dan_zapros, vremya_form_zapros], ensure_ascii=False, separators=(",", ":"))
        return hmac.new(secret_keys_user.encode(), stroka_hash.encode(), hashlib.sha256).hexdigest()
    def proverka(self, hash_podpis: str, vremya_form_zapros: str, dan_zapros, spisok_polzovatelei: list, ispolzovan_podpisi: list):
        try:
            vremya_vs = int(vremya_form_zapros) / 1000
        except (TypeError, ValueError):
            return None
        if abs(datetime.now().timestamp() - vremya_vs) > self.srok_minut * 60:
            return None
        if f"{hash_podpis}:{vremya_form_zapros}" in ispolzovan_podpisi:
            return None
        for polzovatel in spisok_polzovatelei:
            if hmac.compare_digest(self.sverka(dan_zapros, vremya_form_zapros, polzovatel["api_key"]), hash_podpis):
                return polzovatel
        return None
podpis_servis = Podpis()
security = HTTPBearer(auto_error=False)


async def get_current_user(zapros_server: Request, dannie_zagolovka_avtorizacii: Optional[HTTPAuthorizationCredentials] = Depends(security)):
    if not dannie_zagolovka_avtorizacii:
        raise HTTPException(401, "Нет заголовка Authorization")
    ishodnii_zagolovok = dannie_zagolovka_avtorizacii.credentials
    chasti_zagolovka_avtorizacii = ishodnii_zagolovok.split(":")
    if len(chasti_zagolovka_avtorizacii) != 3:
        raise HTTPException(401, "Формат: email:token:vremya")
    id_zamena_email, hash_podpis, vremya_form_zapros = chasti_zagolovka_avtorizacii
    dannie_hranilisha = obekt_s_hranilishem.zagryzka()
    polzovateli_proverki = [perebor_polzovatelei for perebor_polzovatelei in dannie_hranilisha["users"] if perebor_polzovatelei["email"] == id_zamena_email]
    if not polzovateli_proverki:
        raise HTTPException(401, "Пользователь не найден")
    metod_zaprosa = zapros_server.method
    adres_zaprosa = zapros_server.url.path
    telo_zaprosa = (await zapros_server.body()).hex()
    dan_zapros = [metod_zaprosa, adres_zaprosa, zapros_server.url.query, telo_zaprosa, id_zamena_email]
    if len(hash_podpis) != 64 or any(otdel_parametr not in string.hexdigits for otdel_parametr in hash_podpis):
        raise HTTPException(401, "Неверная подпись")
    polzovatel = podpis_servis.proverka(hash_podpis, vremya_form_zapros, dan_zapros, polzovateli_proverki, dannie_hranilisha["used_tokens"])
    if not polzovatel:
        raise HTTPException(401, "Неверный токен, истекло время или токен уже использован")
    dannie_hranilisha["used_tokens"].append(f"{hash_podpis}:{vremya_form_zapros}")
    dannie_hranilisha["used_tokens"] = [otdel_zapis for otdel_zapis in dannie_hranilisha["used_tokens"]
                         if abs(time.time() - int(otdel_zapis.rsplit(":", 1)[1]) / 1000) <= 300]
    obekt_s_hranilishem.sohran(dannie_hranilisha)
    return polzovatel


class zaprosregistraci(BaseModel):
    id_zamena_email: str = Field(alias="email")
    parol_polzovatelya: str = Field(alias="password")
class zaprosautorizat(BaseModel):
    id_zamena_email: str = Field(alias="email")
    parol_polzovatelya: str = Field(alias="password")
class smenaparola(BaseModel):
    old_parol: str = Field(alias="old_password")
    new_parol: str = Field(alias="new_password")
class ContactIn(BaseModel):
    imya: str = Field(alias="first_name")
    familiya: str = Field(alias="last_name")
    nomer_telephona: str = Field(alias="phone")
class ContactPatch(BaseModel):
    id_kontakta: int = Field(alias="id")
    imya: Optional[str] = Field(None, alias="first_name")
    familiya: Optional[str] = Field(None, alias="last_name")
    nomer_telephona: Optional[str] = Field(None, alias="phone")
def log(done_deistv: str, dop_dan: dict, id_done_donedeistv: str):
    dannie_hranilisha = obekt_s_hranilishem.zagryzka()
    dannie_hranilisha["hist"].append({"user": id_done_donedeistv, "act": done_deistv, "pay": dop_dan, "time": datetime.now().isoformat()})
    obekt_s_hranilishem.sohran(dannie_hranilisha)
def get_sorted(dannie_hranilisha, kriterii: str, polzovatel):
    spisok_kontakta = list(dannie_hranilisha["contacts"].get(str(polzovatel["id"]), {}).values())
    if kriterii == "name":
        return sorted(spisok_kontakta, key=lambda kontakt_rasmotrsort: f"{kontakt_rasmotrsort['last_name']} {kontakt_rasmotrsort['first_name']}")
    if kriterii == "phone":
        return sorted(spisok_kontakta, key=lambda kontakt_rasmotrsort: kontakt_rasmotrsort["phone"])
    raise HTTPException(400, "key: name | phone")
def bsearch(otsort_massivkontakts: list, znachenie: str, funkcia_sravnenia) -> dict:
    pr_spisok, levii_poisk, pravii_poisk, kolvo_sravnenii, naidennii_kontakt = [], 0, len(otsort_massivkontakts) - 1, 0, None
    while levii_poisk <= pravii_poisk:
        index = (levii_poisk + pravii_poisk) // 2
        kolvo_sravnenii += 1
        srednii_element_sravnenia = funkcia_sravnenia(otsort_massivkontakts[index])
        pr_spisok.append({"step": kolvo_sravnenii, "l": levii_poisk, "r": pravii_poisk, "m": index, "val": srednii_element_sravnenia})
        if srednii_element_sravnenia == znachenie:
            naidennii_kontakt = otsort_massivkontakts[index]
            break
        elif srednii_element_sravnenia < znachenie:
            levii_poisk = index + 1
        else:
            pravii_poisk = index - 1
    return {"found": naidennii_kontakt, "steps": pr_spisok, "comps": kolvo_sravnenii}


@app.post("/reg", status_code=201)
async def regictraciya(dan_dlya_servera: zaprosregistraci):
    dannie_hranilisha = obekt_s_hranilishem.zagryzka()
    if not re.fullmatch(r"[^@\s:]+@[^@\s:]+\.[^@\s:]+", dan_dlya_servera.id_zamena_email):
        raise HTTPException(400, "Некорректный email")
    for perebor_polzovatelei in dannie_hranilisha["users"]:
        if perebor_polzovatelei["email"] == dan_dlya_servera.id_zamena_email:
            raise HTTPException(400, "Уже есть такой")
    if len(dan_dlya_servera.parol_polzovatelya) < 6:
        raise HTTPException(400, "Пароль короткий")

    id_polzovatelya = len(dannie_hranilisha["users"]) + 1
    secret_keys_user = secrets.token_hex(16)
    hash_parol_polzovatelya = hashlib.sha256(dan_dlya_servera.parol_polzovatelya.encode()).hexdigest()
    new_zareg_polzovatel = {
        "id": id_polzovatelya,
        "email": dan_dlya_servera.id_zamena_email,
        "password_hash": hash_parol_polzovatelya,
        "api_key": secret_keys_user,
    }
    dannie_hranilisha["users"].append(new_zareg_polzovatel)
    obekt_s_hranilishem.sohran(dannie_hranilisha)
    return {"status": 201, "msg": "ОК", "user": dan_dlya_servera.id_zamena_email, "api_key": secret_keys_user}


@app.post("/auto")
async def autorizaciya(dan_dlya_servera: zaprosautorizat):
    dannie_hranilisha = obekt_s_hranilishem.zagryzka()
    polzovatel = next((perebor_polzovatelei for perebor_polzovatelei in dannie_hranilisha["users"] if perebor_polzovatelei["email"] == dan_dlya_servera.id_zamena_email), None)
    if not polzovatel:
        raise HTTPException(404, "Пользователя нет")
    if polzovatel["password_hash"] != hashlib.sha256(dan_dlya_servera.parol_polzovatelya.encode()).hexdigest():
        raise HTTPException(401, "Неверный пароль")
    new_secretkeys_polzovatelya = secrets.token_hex(16)
    polzovatel["api_key"] = new_secretkeys_polzovatelya
    obekt_s_hranilishem.sohran(dannie_hranilisha)
    return {"status": 200, "api_key": new_secretkeys_polzovatelya}


@app.post("/logout")
async def logout(polzovatel: dict = Depends(get_current_user)):
    dannie_hranilisha = obekt_s_hranilishem.zagryzka()
    for perebor_polzovatelei in dannie_hranilisha["users"]:
        if perebor_polzovatelei["id"] == polzovatel["id"]:
            perebor_polzovatelei["api_key"] = secrets.token_hex(16)
            break
    obekt_s_hranilishem.sohran(dannie_hranilisha)
    return {"status": 200, "msg": "Вышли"}
@app.get("/me")
async def poluchit_polzovatelya(polzovatel: dict = Depends(get_current_user)):
    return {"status": 200, "id": polzovatel["id"], "user": polzovatel["email"]}


@app.patch("/password")
async def smena_parola(dan_dlya_servera: smenaparola, polzovatel: dict = Depends(get_current_user)):
    hash_oldparol = hashlib.sha256(dan_dlya_servera.old_parol.encode()).hexdigest()
    if polzovatel["password_hash"] != hash_oldparol:
        raise HTTPException(401, "Неверный старый пароль")
    if len(dan_dlya_servera.new_parol) < 6:
        raise HTTPException(400, "Новый пароль короткий")

    dannie_hranilisha = obekt_s_hranilishem.zagryzka()
    for perebor_polzovatelei in dannie_hranilisha["users"]:
        if perebor_polzovatelei["id"] == polzovatel["id"]:
            perebor_polzovatelei["password_hash"] = hashlib.sha256(dan_dlya_servera.new_parol.encode()).hexdigest()
            new_secretkeys_polzovatelya = secrets.token_hex(16)
            perebor_polzovatelei["api_key"] = new_secretkeys_polzovatelya
            break
    obekt_s_hranilishem.sohran(dannie_hranilisha)
    return {"status": 200, "msg": "Пароль изменен", "api_key": new_secretkeys_polzovatelya}


@app.get("/contacts")
async def get_contacts(
        rezhim_polucheniya_kontaktov: str = Query("list", alias="view"), kriterii: str = Query("name", alias="key"),
        zapros_polzovatelya: Optional[str] = Query(None, alias="q"), id_kontakta: Optional[int] = Query(None, alias="id"),
        nach_index: Optional[int] = Query(None, alias="start"), kon_index: Optional[int] = Query(None, alias="end"),
        polzovatel: dict = Depends(get_current_user)
):
    dannie_hranilisha = obekt_s_hranilishem.zagryzka()
    slovar_kontakta = dannie_hranilisha["contacts"].get(str(polzovatel["id"]), {})
    if rezhim_polucheniya_kontaktov == "list":
        return list(slovar_kontakta.values())
    if rezhim_polucheniya_kontaktov == "id":
        if not id_kontakta: raise HTTPException(400, "Нужен id")
        kontak_obrabotki = slovar_kontakta.get(str(id_kontakta))
        if not kontak_obrabotki: raise HTTPException(404, "Нет такого")
        return kontak_obrabotki
    if rezhim_polucheniya_kontaktov == "range":
        if nach_index is None or kon_index is None: raise HTTPException(400, "Нужны start, end")
        spisok_kontakta = get_sorted(dannie_hranilisha, kriterii, polzovatel)
        return spisok_kontakta[nach_index:kon_index]
    if rezhim_polucheniya_kontaktov == "partial":
        if not zapros_polzovatelya: raise HTTPException(400, "Нужен q")
        zapros_nizhnii = zapros_polzovatelya.lower()
        return [kontak_obrabotki for kontak_obrabotki in slovar_kontakta.values() if
                zapros_nizhnii in kontak_obrabotki["first_name"].lower() or zapros_nizhnii in kontak_obrabotki["last_name"].lower() or zapros_nizhnii in kontak_obrabotki["phone"]]
    if rezhim_polucheniya_kontaktov == "search":
        if not zapros_polzovatelya: raise HTTPException(400, "Нужен q")
        otsort_massivkontakts = get_sorted(dannie_hranilisha, kriterii, polzovatel)
        funkcia_sravnenia = (lambda kontak_obrabotki: f"{kontak_obrabotki['last_name']} {kontak_obrabotki['first_name']}") if kriterii == "name" else (lambda kontak_obrabotki: kontak_obrabotki["phone"])
        resultat_binary = bsearch(otsort_massivkontakts, zapros_polzovatelya.strip(), funkcia_sravnenia)
        log("search", {"q": zapros_polzovatelya}, polzovatel["email"])
        if not resultat_binary["found"]:
            return {"found": False, "steps": resultat_binary["steps"]}
        return {"found": True, "contact": resultat_binary["found"], "steps": resultat_binary["steps"]}
    if rezhim_polucheniya_kontaktov == "sorted":
        return get_sorted(dannie_hranilisha, kriterii, polzovatel)
    raise HTTPException(400, "Неверный view")


@app.post("/contacts")
async def add_contacts(
        rezhim_dobavlenia: str = Query("single", alias="mode"), posit_dobavlenia: str = Query("end", alias="pos"),
        index_dobavleniya_kontakta: Optional[int] = Query(None, alias="after_idx"), kolvo_gen_kontaks: int = Query(10, alias="cnt"), kriterii: str = Query("name", alias="key"),
        dan_dlya_servera: Optional[List[ContactIn]] = None,
        polzovatel: dict = Depends(get_current_user)
):
    dannie_hranilisha = obekt_s_hranilishem.zagryzka()
    def add_one(kontak_obrabotki: ContactIn):
        if not kontak_obrabotki.imya or not kontak_obrabotki.familiya: raise HTTPException(400, "Пустое имя")
        if not kontak_obrabotki.nomer_telephona.isdigit(): raise HTTPException(400, "Телефон не цифры")
        id_kontakta = dannie_hranilisha["next_id"]
        obekt_sozdkontakta = {"id": id_kontakta, "first_name": kontak_obrabotki.imya, "last_name": kontak_obrabotki.familiya, "phone": kontak_obrabotki.nomer_telephona}
        dannie_hranilisha["contacts"].setdefault(str(polzovatel["id"]), {})[str(id_kontakta)] = obekt_sozdkontakta
        dannie_hranilisha["next_id"] += 1
        return obekt_sozdkontakta
    if rezhim_dobavlenia == "single":
        if not dan_dlya_servera or len(dan_dlya_servera) != 1: raise HTTPException(400, "Нужен 1 контакт")
        obekt_sozdkontakta = add_one(dan_dlya_servera[0])
        obekt_s_hranilishem.sohran(dannie_hranilisha)
        log("add", {"id": obekt_sozdkontakta["id"]}, polzovatel["email"])
        return obekt_sozdkontakta
    if rezhim_dobavlenia == "bulk":
        if not dan_dlya_servera: raise HTTPException(400, "Нужен список")
        spisok_donkontakt = [add_one(kontak_obrabotki) for kontak_obrabotki in dan_dlya_servera]
        obekt_s_hranilishem.sohran(dannie_hranilisha)
        log("bulk", {"cnt": len(spisok_donkontakt)}, polzovatel["email"])
        return {"added": len(spisok_donkontakt)}
    if rezhim_dobavlenia == "gen":
        if not 1 <= kolvo_gen_kontaks <= 10000:
            raise HTTPException(400, "cnt: 1–10000")
        imya_random = ["Иван", "Пётр", "Анна"];
        familiya_random = ["Иванов", "Петров"]
        spisok_donkontakt = []
        for _ in range(kolvo_gen_kontaks):
            id_kontakta = dannie_hranilisha["next_id"]
            obekt_sozdkontakta = {"id": id_kontakta, "first_name": random.choice(imya_random), "last_name": random.choice(familiya_random),
                   "phone": "".join(random.choices(string.digits, k=11))}
            dannie_hranilisha["contacts"].setdefault(str(polzovatel["id"]), {})[str(id_kontakta)] = obekt_sozdkontakta
            dannie_hranilisha["next_id"] += 1
            spisok_donkontakt.append(obekt_sozdkontakta)
        obekt_s_hranilishem.sohran(dannie_hranilisha)
        log("gen", {"cnt": len(spisok_donkontakt)}, polzovatel["email"])
        return {"added": len(spisok_donkontakt)}
    if rezhim_dobavlenia == "insert":
        if not dan_dlya_servera or len(dan_dlya_servera) != 1: raise HTTPException(400, "Нужен 1 контакт")
        spisok_kontakta = list(dannie_hranilisha["contacts"].get(str(polzovatel["id"]), {}).values())
        if posit_dobavlenia == "after":
            if index_dobavleniya_kontakta is None or not (0 <= index_dobavleniya_kontakta < len(spisok_kontakta)): raise HTTPException(400, "after_idx вне диапазона")
        elif posit_dobavlenia not in ("start", "end"):
            raise HTTPException(400, "pos: start | end | after")
        obekt_sozdkontakta = add_one(dan_dlya_servera[0])
        if posit_dobavlenia == "start":
            spisok_kontakta.insert(0, obekt_sozdkontakta)
        elif posit_dobavlenia == "after":
            spisok_kontakta.insert(index_dobavleniya_kontakta + 1, obekt_sozdkontakta)
        else:
            spisok_kontakta.append(obekt_sozdkontakta)
        dannie_hranilisha["contacts"][str(polzovatel["id"])] = {str(kontak_obrabotki["id"]): kontak_obrabotki for kontak_obrabotki in spisok_kontakta}
        obekt_s_hranilishem.sohran(dannie_hranilisha)
        log("insert", {"id": obekt_sozdkontakta["id"], "pos": posit_dobavlenia}, polzovatel["email"])
        return obekt_sozdkontakta
    raise HTTPException(400, "Неверный mode")


@app.patch("/contacts")
async def upd_contact(dan_dlya_servera: ContactPatch, polzovatel: dict = Depends(get_current_user)):
    dannie_hranilisha = obekt_s_hranilishem.zagryzka()
    kontak_obrabotki = dannie_hranilisha["contacts"].get(str(polzovatel["id"]), {}).get(str(dan_dlya_servera.id_kontakta))
    if not kontak_obrabotki: raise HTTPException(404, "Нет контакта")
    izm_dan_kontakt = dan_dlya_servera.model_dump(exclude_unset=True, exclude={"id_kontakta"}, by_alias=True)
    if "phone" in izm_dan_kontakt and (not isinstance(izm_dan_kontakt["phone"], str) or not izm_dan_kontakt["phone"].isdigit()): raise HTTPException(400, "Плохой тел")
    if any(not isinstance(izm_dan_kontakt[otdel_parametr], str) or not izm_dan_kontakt[otdel_parametr].strip()
           for otdel_parametr in ("first_name", "last_name") if otdel_parametr in izm_dan_kontakt):
        raise HTTPException(400, "Пустое имя")
    kontak_obrabotki.update(izm_dan_kontakt)
    obekt_s_hranilishem.sohran(dannie_hranilisha)
    log("upd", {"id": dan_dlya_servera.id_kontakta}, polzovatel["email"])
    return kontak_obrabotki


@app.delete("/contacts")
async def del_contacts(
        rezhim_udaleniya: str = Query("one", alias="target"), id_kontakta: Optional[int] = Query(None, alias="id"),
        polzovatel: dict = Depends(get_current_user)
):
    dannie_hranilisha = obekt_s_hranilishem.zagryzka()
    if rezhim_udaleniya == "one":
        if not id_kontakta: raise HTTPException(400, "Нужен id")
        if str(id_kontakta) not in dannie_hranilisha["contacts"].get(str(polzovatel["id"]), {}): raise HTTPException(404, "Нет такого")
        del dannie_hranilisha["contacts"][str(polzovatel["id"])][str(id_kontakta)]
        obekt_s_hranilishem.sohran(dannie_hranilisha)
        log("del", {"id": id_kontakta}, polzovatel["email"])
        return {"msg": "Удален"}
    if rezhim_udaleniya == "all":
        dannie_hranilisha["contacts"].pop(str(polzovatel["id"]), None)
        obekt_s_hranilishem.sohran(dannie_hranilisha)
        log("clear", {}, polzovatel["email"])
        return {"msg": "Очищено"}
    if rezhim_udaleniya == "history":
        dannie_hranilisha["hist"] = [otdel_zapis for otdel_zapis in dannie_hranilisha["hist"] if otdel_zapis.get("user") != polzovatel["email"]]
        obekt_s_hranilishem.sohran(dannie_hranilisha)
        return {"msg": "История очищена"}
    raise HTTPException(400, "Неверный target")


@app.get("/history")
async def get_history(polzovatel: dict = Depends(get_current_user)):
    dannie_hranilisha = obekt_s_hranilishem.zagryzka()
    return [otdel_zapis for otdel_zapis in dannie_hranilisha["hist"] if otdel_zapis.get("user") == polzovatel["email"]]


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)