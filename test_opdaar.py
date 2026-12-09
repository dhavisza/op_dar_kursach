put_osnprogramma = pathlib.Path(__file__).with_name("kursach dar.py")
specifikacia = importlib.util.spec_from_file_location("opdaar_app", put_osnprogramma)
modul_program = importlib.util.module_from_spec(specifikacia)
specifikacia.loader.exec_module(modul_program)

@pytest.fixture
def test_fix(tmp_path, monkeypatch):
    put_vrpapka = tmp_path
    obekt_vrzamena = monkeypatch
    test_hranilishe = modul_program.Hranilishe("db.json")
    test_hranilishe.nazvanie_file_hranilishe = str(put_vrpapka / "db.json")
    obekt_vrzamena.setattr(modul_program, "obekt_s_hranilishem", test_hranilishe)

    test_client = TestClient(modul_program.app)
    otvet_test_zaprosa = test_client.post("/reg", json={"email": "tester@example.com", "password": "Pass123"})
    polzovatel = {"id": 1, "email": "tester@example.com", "api_key": otvet_test_zaprosa.json()["api_key"]}
    test_client.event_hooks["request"].append(partial(podpisat, id_zamena_email=polzovatel["email"], secret_keys_user=polzovatel["api_key"]))
    yield test_client, test_hranilishe, polzovatel
    test_client.close()


def register(client_reg, id_zamena_email="alice@example.com", parol_polzovatelya="secret123"):
    return client_reg.post(
        "/reg",
        json={"email": id_zamena_email, "password": parol_polzovatelya}
    )


def test_registration_success(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    otvet_test_zaprosa = register(test_client)
    assert otvet_test_zaprosa.status_code == 201
    assert otvet_test_zaprosa.json()["user"] == "alice@example.com"
    assert otvet_test_zaprosa.json()["api_key"]


def test_registration_duplicate(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    assert register(test_client).status_code == 201
    assert register(test_client).status_code == 400


def test_registration_short_password(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    otvet_test_zaprosa = register(test_client, parol_polzovatelya="123")
    assert otvet_test_zaprosa.status_code == 400


def test_login_unknown_user(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    otvet_test_zaprosa = test_client.post(
        "/auto",
        json={"email": "nobody@example.com", "password": "x"}
    )
    assert otvet_test_zaprosa.status_code == 404


def test_login_wrong_password(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    register(test_client)
    otvet_test_zaprosa = test_client.post(
        "/auto",
        json={"email": "alice@example.com", "password": "wrong"}
    )
    assert otvet_test_zaprosa.status_code == 401


def test_add_contact_success(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    otvet_test_zaprosa = test_client.post(
        "/contacts?mode=single",
        json=[{
            "first_name": "Ivan",
            "last_name": "Ivanov",
            "phone": "12345678901"
        }]
    )
    assert otvet_test_zaprosa.status_code == 200
    assert otvet_test_zaprosa.json()["id"] == 1


def test_add_contact_non_numeric_phone(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    otvet_test_zaprosa = test_client.post(
        "/contacts?mode=single",
        json=[{
            "first_name": "Ivan",
            "last_name": "Ivanov",
            "phone": "abc"
        }]
    )
    assert otvet_test_zaprosa.status_code == 400


def test_add_contact_empty_name(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    otvet_test_zaprosa = test_client.post(
        "/contacts?mode=single",
        json=[{
            "first_name": "",
            "last_name": "Ivanov",
            "phone": "12345678901"
        }]
    )
    assert otvet_test_zaprosa.status_code == 400


def test_add_contact_bulk(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    dan_test = [
        {
            "first_name": "Ivan",
            "last_name": "Ivanov",
            "phone": "11111111111"
        },
        {
            "first_name": "Anna",
            "last_name": "Petrova",
            "phone": "22222222222"
        }
    ]
    otvet_test_zaprosa = test_client.post("/contacts?mode=bulk", json=dan_test)
    assert otvet_test_zaprosa.status_code == 200
    assert otvet_test_zaprosa.json()["added"] == 2


def test_get_contacts_list(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    test_client.post(
        "/contacts?mode=single",
        json=[{
            "first_name": "Ivan",
            "last_name": "Ivanov",
            "phone": "12345678901"
        }]
    )
    otvet_test_zaprosa = test_client.get("/contacts?view=list")
    assert otvet_test_zaprosa.status_code == 200
    assert len(otvet_test_zaprosa.json()) == 1


def test_get_contact_by_id(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    test_client.post(
        "/contacts?mode=single",
        json=[{
            "first_name": "Ivan",
            "last_name": "Ivanov",
            "phone": "12345678901"
        }]
    )
    otvet_test_zaprosa = test_client.get("/contacts?view=id&id=1")
    assert otvet_test_zaprosa.status_code == 200
    assert otvet_test_zaprosa.json()["id"] == 1


def test_get_missing_contact_id(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    otvet_test_zaprosa = test_client.get("/contacts?view=id&id=999")
    assert otvet_test_zaprosa.status_code == 404


def test_partial_search(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    test_client.post(
        "/contacts?mode=single",
        json=[{
            "first_name": "Ivan",
            "last_name": "Ivanov",
            "phone": "12345678901"
        }]
    )
    otvet_test_zaprosa = test_client.get("/contacts?view=partial&q=iva")
    assert otvet_test_zaprosa.status_code == 200
    assert len(otvet_test_zaprosa.json()) == 1


def test_update_contact(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    test_client.post(
        "/contacts?mode=single",
        json=[{
            "first_name": "Ivan",
            "last_name": "Ivanov",
            "phone": "12345678901"
        }]
    )
    otvet_test_zaprosa = test_client.patch(
        "/contacts",
        json={"id": 1, "first_name": "Petr"}
    )
    assert otvet_test_zaprosa.status_code == 200
    assert otvet_test_zaprosa.json()["first_name"] == "Petr"


def test_update_invalid_phone(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    test_client.post(
        "/contacts?mode=single",
        json=[{
            "first_name": "Ivan",
            "last_name": "Ivanov",
            "phone": "12345678901"
        }]
    )
    otvet_test_zaprosa = test_client.patch(
        "/contacts",
        json={"id": 1, "phone": "phone"}
    )
    assert otvet_test_zaprosa.status_code == 400


def test_delete_contact(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    test_client.post(
        "/contacts?mode=single",
        json=[{
            "first_name": "Ivan",
            "last_name": "Ivanov",
            "phone": "12345678901"
        }]
    )
    otvet_test_zaprosa = test_client.delete("/contacts?target=one&id=1")
    assert otvet_test_zaprosa.status_code == 200
    assert test_client.get("/contacts?view=list").json() == []


def test_delete_missing_contact(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    otvet_test_zaprosa = test_client.delete("/contacts?target=one&id=99")
    assert otvet_test_zaprosa.status_code == 404


def test_sorted_contacts(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    test_client.post(
        "/contacts?mode=bulk",
        json=[
            {
                "first_name": "Z",
                "last_name": "Zed",
                "phone": "222"
            },
            {
                "first_name": "A",
                "last_name": "Alpha",
                "phone": "111"
            }
        ]
    )
    otvet_test_zaprosa = test_client.get("/contacts?view=sorted&key=name")
    assert otvet_test_zaprosa.status_code == 200
    assert otvet_test_zaprosa.json()[0]["last_name"] == "Alpha"


def test_generate_contacts(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    otvet_test_zaprosa = test_client.post("/contacts?mode=gen&cnt=3")
    assert otvet_test_zaprosa.status_code == 200
    assert otvet_test_zaprosa.json()["added"] == 3


def test_signature_body_tampering(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    zapros_server = test_client.build_request("POST", "/contacts", json=[
        {"first_name": "Ivan", "last_name": "Ivanov", "phone": "111"}])
    zagolovk_test_zaprosa = zagolovki(zapros_server, polzovatel["email"], polzovatel["api_key"])
    otvet_test_zaprosa = test_client.post("/contacts", headers=zagolovk_test_zaprosa, json=[
        {"first_name": "Ivan", "last_name": "Ivanov", "phone": "222"}])
    assert otvet_test_zaprosa.status_code == 401
    assert test_client.get("/contacts").json() == []


def test_signature_query_tampering(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    zagolovk_test_zaprosa = zagolovki(test_client.build_request("GET", "/contacts?view=list"), polzovatel["email"], polzovatel["api_key"])
    assert test_client.get("/contacts?view=sorted", headers=zagolovk_test_zaprosa).status_code == 401


def test_signature_replay(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    zagolovk_test_zaprosa = zagolovki(test_client.build_request("GET", "/me"), polzovatel["email"], polzovatel["api_key"])
    assert test_client.get("/me", headers=zagolovk_test_zaprosa).status_code == 200
    assert test_client.get("/me", headers=zagolovk_test_zaprosa).status_code == 401


def test_signature_expired(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    zagolovk_test_zaprosa = zagolovki(test_client.build_request("GET", "/me"), polzovatel["email"], polzovatel["api_key"], str(int(time.time()*1000)-301000))
    assert test_client.get("/me", headers=zagolovk_test_zaprosa).status_code == 401


def test_no_signature(test_fix):
    with TestClient(modul_program.app) as test_client:
        assert test_client.get("/me").status_code == 401


def test_private_contacts(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    assert test_client.post("/contacts", json=[{"first_name":"Ivan", "last_name":"Ivanov", "phone":"111"}]).status_code == 200
    with TestClient(modul_program.app) as client_reg:
        otvet_test_zaprosa = client_reg.post("/reg", json={"email":"other@example.com", "password":"Pass123"})
        client_reg.event_hooks["request"].append(partial(podpisat, id_zamena_email="other@example.com", secret_keys_user=otvet_test_zaprosa.json()["api_key"]))
        assert client_reg.get("/contacts").json() == []
        assert client_reg.patch("/contacts", json={"id":1,"phone":"999"}).status_code == 404
        assert client_reg.delete("/contacts?target=one&id=1").status_code == 404
        assert client_reg.get("/history").json() == []
        assert client_reg.delete("/contacts?target=all").status_code == 200
    assert len(test_client.get("/contacts").json()) == 1


def test_insert_position(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    for zapros_polzovatelya, ozhidanie in [("single", [1]), ("insert&pos=start", [2,1]), ("insert&pos=after&after_idx=0", [2,3,1]), ("insert&pos=end", [2,3,1,4])]:
        assert test_client.post("/contacts?mode="+zapros_polzovatelya, json=[{"first_name":"Ivan", "last_name":"Ivanov", "phone":"111"}]).status_code == 200
        assert [kontak_obrabotki["id"] for kontak_obrabotki in test_client.get("/contacts").json()] == ozhidanie


def test_binary_search(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    assert test_client.post("/contacts?mode=bulk", json=[{"first_name":"Ivan", "last_name":"Ivanov", "phone":"111"}, {"first_name":"Anna", "last_name":"Petrova", "phone":"222"}]).status_code == 200
    resultat_binary = test_client.get("/contacts?view=search&key=name&q=Petrova Anna").json()
    assert resultat_binary["found"] is True
    assert resultat_binary["contact"]["phone"] == "222"
    assert len(resultat_binary["steps"]) == 2
    assert test_client.get("/contacts?view=search&key=phone&q=111").json()["found"] is True
    assert test_client.get("/contacts?view=search&key=phone&q=999").json()["found"] is False


def test_password_rotation(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    otvet_test_zaprosa = test_client.patch("/password", json={"old_password":"Pass123", "new_password":"NewPass789"})
    assert otvet_test_zaprosa.status_code == 200
    assert otvet_test_zaprosa.json()["api_key"] != polzovatel["api_key"]
    assert test_client.get("/me").status_code == 401
    assert test_client.post("/auto", json={"email":polzovatel["email"],"password":"NewPass789"}).status_code == 200


def test_logout_rotation(test_fix):
    test_client, test_hranilishe, polzovatel = test_fix
    assert test_client.post("/logout").status_code == 200
    assert test_client.get("/me").status_code == 401