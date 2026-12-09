import hashlib
import hmac
import json
import time
import httpx


def zagolovki(zapros_server, id_zamena_email, secret_keys_user,
              vremya_form_zapros=None):
    if vremya_form_zapros is None:
        vremya_form_zapros = str(max(time.time_ns() // 1_000_000,
                                    zagolovki.vremya_form_zapros + 1))
        zagolovki.vremya_form_zapros = int(vremya_form_zapros)
    metod_zaprosa = zapros_server.method
    adres_zaprosa = zapros_server.url.path
    telo_zaprosa = zapros_server.content.hex()
    dan_zapros = [metod_zaprosa, adres_zaprosa,
                  zapros_server.url.query.decode(), telo_zaprosa,
                  id_zamena_email]
    stroka_hash = json.dumps([dan_zapros, str(vremya_form_zapros)],
                             ensure_ascii=False, separators=(",", ":"))
    hash_podpis = hmac.new(secret_keys_user.encode(), stroka_hash.encode(),
                           hashlib.sha256).hexdigest()
    return {"Authorization": f"Bearer {id_zamena_email}:{hash_podpis}:{vremya_form_zapros}"}


zagolovki.vremya_form_zapros = 0


def podpisat(zapros_server, id_zamena_email, secret_keys_user):
    if zapros_server.url.path not in ("/reg", "/auto") and "Authorization" not in zapros_server.headers:
        zapros_server.headers.update(zagolovki(zapros_server, id_zamena_email, secret_keys_user))


def otpravit(test_client, metod_zaprosa, adres_zaprosa,
             id_zamena_email, secret_keys_user, dan_dlya_servera=None):
    zapros_server = test_client.build_request(metod_zaprosa, adres_zaprosa,
                                             json=dan_dlya_servera)
    zapros_server.headers.update(zagolovki(zapros_server, id_zamena_email, secret_keys_user))
    return test_client.send(zapros_server)


class Klient:
    def __init__(self, test_client):
        self.test_client = test_client
        self.id_zamena_email = ''
        self.secret_keys_user = ''

    def zapros(self, metod_zaprosa, adres_zaprosa, dan_dlya_servera=None, parametry=None):
        try:
            zapros_server = self.test_client.build_request(metod_zaprosa, adres_zaprosa, params=parametry, json=dan_dlya_servera)
            if adres_zaprosa not in ('/reg', '/auto'):
                podpisat(zapros_server, self.id_zamena_email, self.secret_keys_user)
            otvet = self.test_client.send(zapros_server)
            print('HTTP:', otvet.status_code)
            if not otvet.is_success:
                print('Ошибка:', otvet.json().get('detail'))
                return None
            return otvet.json()
        except httpx.RequestError as oshibka:
            print('Ошибка соединения:', oshibka)
            return None

    def vhod(self, registracia=False):
        id_zamena_email = input('Email: ').strip()
        parol_polzovatelya = input('Пароль: ')
        otvet = self.zapros('POST', '/reg' if registracia else '/auto', {'email': id_zamena_email, 'password': parol_polzovatelya})
        if otvet is not None:
            self.id_zamena_email = id_zamena_email
            self.secret_keys_user = otvet['api_key']
            print('Регистрация успешна' if registracia else 'Авторизация успешна')

    def smena_parola(self):
        otvet = self.zapros('PATCH', '/password', {'old_password': input('Старый пароль: '), 'new_password': input('Новый пароль: ')})
        if otvet is not None:
            self.secret_keys_user = otvet['api_key']
            print('Пароль изменён')

    def vyhod(self):
        if self.zapros('POST', '/logout') is not None:
            self.secret_keys_user = ''
            self.id_zamena_email = ''
            print('Вы вышли из системы')


def pechat(otvet):
    if otvet is not None:
        print(json.dumps(otvet, ensure_ascii=False, indent=2))


def vvod_kontakta():
    return {'first_name': input('Имя: ').strip(), 'last_name': input('Фамилия: ').strip(), 'phone': input('Телефон: ').strip()}


def kriterii_poisk():
    vybor = input('1 — фамилия и имя, 2 — телефон: ')
    if vybor not in ('1', '2'):
        raise ValueError('Выберите 1 или 2')
    return 'name' if vybor == '1' else 'phone'


def binary_poisk(klient):
    kriterii = kriterii_poisk()
    znachenie = input('Введите фамилию и имя точно как в справочнике: ' if kriterii == 'name' else 'Введите телефон: ')
    resultat_binary = klient.zapros('GET', '/contacts', parametry={'view': 'search', 'key': kriterii, 'q': znachenie})
    if resultat_binary is None:
        return
    print('\nШаги бинарного поиска (индексы с нуля):')
    for shag in resultat_binary['steps']:
        print(f"Шаг {shag['step']}: левая граница = {shag['l']}, правая = {shag['r']}, середина = {shag['m']}, значение = {shag['val']}")
    print('Количество сравнений:', len(resultat_binary['steps']))
    if resultat_binary['found']:
        print('Контакт найден:')
        pechat(resultat_binary['contact'])
    else:
        print('Контакт не найден')


def nachalnyj_ekran(klient):
    while not klient.secret_keys_user:
        print('\n=== ТЕЛЕФОННЫЙ СПРАВОЧНИК: ВХОД ===\n1. Регистрация\n2. Авторизация\n0. Выход из приложения')
        vybor = input('Выберите действие: ')
        if vybor == '1':
            klient.vhod(True)
        elif vybor == '2':
            klient.vhod()
        elif vybor == '0':
            return False
        else:
            print('Неверный ввод')
    return True


def osnovnoe_menyu(klient):
    while klient.secret_keys_user:
        print(f'\n=== ТЕЛЕФОННЫЙ СПРАВОЧНИК ({klient.id_zamena_email}) ===')
        print('1. Информация о пользователе\n2. Изменить пароль\n3. Добавить контакт\n4. Добавить несколько контактов\n5. Все контакты\n6. Найти контакт по ID\n7. Частичный поиск\n8. Бинарный поиск\n9. Сортировка\n10. Изменить контакт\n11. Удалить контакт\n12. Генерация контактов\n13. Вставить контакт на позицию\n14. История операций\n15. Очистить историю\n16. Удалить все контакты\n17. Получить диапазон контактов\n0. Выйти из системы')
        vybor = input('Выберите действие: ')
        try:
            if vybor == '1':
                pechat(klient.zapros('GET', '/me'))
            elif vybor == '2':
                klient.smena_parola()
            elif vybor == '3':
                pechat(klient.zapros('POST', '/contacts', [vvod_kontakta()], {'mode': 'single'}))
            elif vybor == '4':
                kolvo = int(input('Количество контактов: '))
                if not 1 <= kolvo <= 10000:
                    raise ValueError('Количество: от 1 до 10000')
                pechat(klient.zapros('POST', '/contacts', [vvod_kontakta() for _ in range(kolvo)], {'mode': 'bulk'}))
            elif vybor == '5':
                pechat(klient.zapros('GET', '/contacts', parametry={'view': 'list'}))
            elif vybor == '6':
                pechat(klient.zapros('GET', '/contacts', parametry={'view': 'id', 'id': int(input('ID: '))}))
            elif vybor == '7':
                pechat(klient.zapros('GET', '/contacts', parametry={'view': 'partial', 'q': input('Поисковая строка: ')}))
            elif vybor == '8':
                binary_poisk(klient)
            elif vybor == '9':
                pechat(klient.zapros('GET', '/contacts', parametry={'view': 'sorted', 'key': kriterii_poisk()}))
            elif vybor == '10':
                izm_dan_kontakt = {'id': int(input('ID: '))}
                for pole, nazvanie in [('first_name', 'Имя'), ('last_name', 'Фамилия'), ('phone', 'Телефон')]:
                    znachenie = input(nazvanie + ' (Enter — не менять): ').strip()
                    if znachenie:
                        izm_dan_kontakt[pole] = znachenie
                pechat(klient.zapros('PATCH', '/contacts', izm_dan_kontakt))
            elif vybor == '11':
                pechat(klient.zapros('DELETE', '/contacts', parametry={'target': 'one', 'id': int(input('ID: '))}))
            elif vybor == '12':
                pechat(klient.zapros('POST', '/contacts', parametry={'mode': 'gen', 'cnt': int(input('Количество: '))}))
            elif vybor == '13':
                posit = input('Позиция (start / end / after): ').strip()
                parametry = {'mode': 'insert', 'pos': posit}
                if posit == 'after':
                    parametry['after_idx'] = int(input('Индекс (с нуля): '))
                pechat(klient.zapros('POST', '/contacts', [vvod_kontakta()], parametry))
            elif vybor == '14':
                pechat(klient.zapros('GET', '/history'))
            elif vybor in ('15', '16'):
                if input('Подтвердите удаление (да/нет): ').lower() == 'да':
                    pechat(klient.zapros('DELETE', '/contacts', parametry={'target': 'history' if vybor == '15' else 'all'}))
            elif vybor == '17':
                pechat(klient.zapros('GET', '/contacts', parametry={'view': 'range', 'key': kriterii_poisk(), 'start': int(input('Начальный индекс: ')), 'end': int(input('Конечный индекс (не включается): '))}))
            elif vybor == '0':
                klient.vyhod()
            else:
                print('Неверный ввод')
        except ValueError as oshibka:
            print('Некорректный ввод:', oshibka)


def main():
    with httpx.Client(base_url='http://127.0.0.1:8000') as test_client:
        klient = Klient(test_client)
        while nachalnyj_ekran(klient):
            osnovnoe_menyu(klient)
        print('До свидания')


if __name__ == '__main__':
    main()
