##############################################################
# Shelly lämminvesivaraajan pörssiohjaus RPC schedule API:lla
# Erkki Mehtälä 3.12.2026
##############################################################

# DONE poista vanhat skedulit ennen uusien luontia
# DONE wifi pois päältä - ei saa lähetettyä shellyyn - ei näy lokissa eikä mailissa - KORJAA!
# DONE koodaa optio missä ei shelly salasanaa
# DONE testaa ilman mailia
# TODO jos ei saa puolenyöhön mennessä asetettua ajastusta, yritetään samalle päivää (tämä liian monimutkainen ehkä, pitäisi seuraava päivä rinnakkain ajastaa 14:15 jälkeen)
# TODO scriptin käynnistys koneen startuppiin (sähkökatko, viruspäivitys+reset tms)
# DONE virhekäsittelyt: try/except. Run_task luupissa.
# DONE logit tiedostoon päiväkohtaisesti
# TODO DayForward: jos ajetaan ennen kuin tunnit julkaistu anna virheilmoitus tai yritä esim 15min välein
# TODO TodayAndDayForward: vaihdetaan kalliimpi halvempaan seuraavan vuorokauden tuntiin
# DONE lähetä maili käyttäjälle listalla valituista periodeista, jos fail niin virheilmo ja lokitiedosto.
# TODO windows peruskäyttäjille vaihtoehtoisesti EXE python skriptin sijaan
# TODO varttien hajautus eri tunneille jos melkein yhtä halpoja tunteja jäljellä (tehomaksun välttämiseksi)

# DONE kun tehdään uudet ajastukset huomiselle, tuhotaan vanhemmat olemassa olevat ajastukset kuin nykyhetki. Itse asiassa tuhotaan kaikki
#ja liitetään ajamattomat uusiin. Jos puolenyön kahden puolen on ajastukset ne näin yhdistetään.
# TODO ajastusten siirto seuraavalle vuorokaudelle jos silloin halvempaa. Muistiin montako varttia siirretty, sirretyillä maksimi määrä jotta ei jäähdy liikaa.
# TODO energiaennusteen käyttö ja ajastusten siirto pitkin viikkoa, viikonlopun halpoja aikoja odotellessa
# TODO pidä huoli ettei shellyn 20 ajastuksen yläraja ylity
# DONE koodin pilkkominen useisiin tiedostoihin

import sys
import os
import requests
from datetime import datetime as dt
import traceback
from pathlib import Path
from config import BASE_DIR, TODAY_URL, TOMORROW_URL, WEEKDAYS, g
from shelly_api import create_schedule, fetch_remaining_today_and_clear
from loguru import logger
import json

def save_prices_to_json(prices_data: list[dict], folder: str = "price_history"):
    """Saves raw spot-price JSON response to price_history/prices_YYYY-MM-DD.json."""
    if not prices_data:
        return

    first_item = next(iter(prices_data))
    first_dt = datetime.fromisoformat(first_item["DateTime"])
    date_str = first_dt.strftime("%Y-%m-%d")

    target_dir = os.path.join(BASE_DIR, folder)
    os.makedirs(target_dir, exist_ok=True)

    file_path = os.path.join(target_dir, f"prices_{date_str}.json")
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(prices_data, f, indent=2, ensure_ascii=False)


def list_items(items):
    print("*** List of %d hours ***\n" %len(items))
    for i in items:
        print(type(i))
        print("Rank:")
        print(i["Rank"])
        print("DateTime:")
        print(i["DateTime"])
        print("PriceNoTax:")
        print(i["PriceNoTax"])
        print("\n")

def get_price_data(_time_now, mode):
    #res = requests.get("https://api.spot-hinta.fi/Today?priceResolution=60")
    #res = requests.get("https://api.spot-hinta.fi/TodayAndDayForward?priceResolution=60")

    if g.TIME_15 == True:
        priceResolution = ""
    else:
        priceResolution = "?priceResolution=60"

    if mode == "tomorrow":
        res = requests.get(TOMORROW_URL + priceResolution)
    else:
        res = requests.get(TODAY_URL + priceResolution)

    items = res.json()
    save_prices_to_json(items)

    items2 = []
    print("Count of time periods: %d" %len(items))
    print(items[0]['DateTime'])
    #OTETAAN MENNEET TUNNIT MYOS TANAAN
    #for i in range(len(items)):
    #    items2.append(items[i])
    #return sorted(items2, key=lambda d: d['Rank'])
    return sorted(items, key=lambda d: d['Rank'])
def merge_sequential_periods(on_l, off_l):
    opt_on_l = list(on_l)
    opt_off_l = list(off_l)
    for i in range(len(on_l)):
        for j in range(len(off_l)):
            if on_l[i] == off_l[j]:
                opt_on_l.remove(on_l[i])
                opt_off_l.remove(off_l[j])
    print('')
    return opt_on_l, opt_off_l

def pick_time_info_from_date(periods_sorted,
                             weekday_now, date_now):
    time_periods2add = []
    time_period_add_cnt = 0
    i = 0
    #for i in range(0, cheapest_hours):
    while time_period_add_cnt < g.CHEAPEST_PERIODS:
        cheap_time = periods_sorted[i]['DateTime']
        #print(cheap_time)
        #print('Rank {}'.format(hours_sorted[i]['Rank']))
        #print('PriceWithTax {}'.format(hours_sorted[i]['PriceWithTax']))

        date_cheap = cheap_time.split("T")[0]
        #print("date_cheap {}".format(date_cheap))

        if date_cheap == date_now:
            weekday = weekday_now #weekdays[w]
        else:
            weekday = (weekday_now+1) % 7 #weekdays[w+1]

        hour = cheap_time.split("T")[1].split(":")[0]
        minutes = cheap_time.split("T")[1].split(":")[1]
        if hour[0] == '0': #etunolla pois
            hour = hour[1]
        if minutes[0] == '0': #etunolla pois
            minutes = minutes[1]

        record = [hour, minutes, weekday]
        time_periods2add.append(record)
        time_period_add_cnt = time_period_add_cnt + 1
        print("*** %d. cheapest" % (time_period_add_cnt))
        print(cheap_time)
        print("date_cheap {}".format(date_cheap))
        print("HOUR  " + hour)
        print("MINUTES  " + minutes + "\n")

        i = i + 1

    return time_periods2add

def set_power_on_off_times(periods2add, cheapest_count):
    on_list = []
    off_list = []

    for i in range(cheapest_count):
        hour_on = periods2add[i][0]
        minutes_on = periods2add[i][1] if g.TIME_15 else "0"
        weekday_idx = periods2add[i][2]
        weekday_on = WEEKDAYS[weekday_idx]

        on_list.append([hour_on, minutes_on, weekday_on])

        # Default off-time values (updated below if hour/day changes)
        hour_off = hour_on
        minutes_off = "0"
        weekday_off = weekday_on

        if not g.TIME_15:
            if hour_on == "23":
                hour_off = "0"
                weekday_off = WEEKDAYS[(weekday_idx + 1) % 7]
            else:
                hour_off = str(int(hour_on) + 1)
        else:
            if hour_on == "23" and minutes_on == "45":
                hour_off = "0"
                weekday_off = WEEKDAYS[(weekday_idx + 1) % 7]
            elif minutes_on == "45":
                hour_off = str(int(hour_on) + 1)
            else:
                minutes_off = str(int(minutes_on) + 15)

        off_list.append([hour_off, minutes_off, weekday_off])

    return on_list, off_list


# EI KÄYTÖSSÄ; olisiko yksinkertaisempi uusien ajastusten rakentamiseen, muuntaa Pythonin datetime-olion
# Shellyn cron-merkkijonoksi g.TIME_15-muuttujan mukaan
'''def build_timespec(target_dt: datetime) -> str:
    """Helper to generate a Shelly cron timespec respecting g.TIME_15."""
    weekday_str = WEEKDAYS[target_dt.weekday()]
    minute = target_dt.minute if g.TIME_15 else 0
    return f"0 {minute} {target_dt.hour} * * {weekday_str}"'''

def set_schedules_to_shelly(time_list, switch_on):
    report = []
    for i in range(0, len(time_list)):
    #i=0
        hour = time_list[i][0]
        minutes = time_list[i][1]
        weekday = time_list[i][2]
        res = create_schedule(minutes, hour, weekday, switch_on)
        report.append(res)
    return report


def add_additional_price_data(ite):
    ite2 = []
    for i in range(len(ite)):
        hour = int(ite[i]['DateTime'].split("T")[1].split(":")[0])
        if (hour >= 7) and (hour <= 22):
            price_with_tax = ite[i]['PriceWithTax'] + g.DAY_PRICE_ADD
        else:
            price_with_tax = ite[i]['PriceWithTax']
        record = {
            'DateTime': ite[i]['DateTime'],
            'PriceWithTax': price_with_tax,
            'Rank': ite[i]['Rank']
        }
        ite2.append(record)
    return sorted(ite2, key=lambda d: d['PriceWithTax'])

def send_mail(mail_report: str | Path | list, is_error: bool = False):
    import yagmail

    if is_error:
        subject = f"VIRHE: Shelly-ohjaus ({g.SHELLY_DEVICE_NAME})"
        intro_text = "Ohjelman suorituksessa tapahtui virhe. Liitteenä päivän lokitiedosto:"
    else:
        subject = f"Shelly schedules for day ({g.SHELLY_DEVICE_NAME})"
        intro_text = "Shelly switch ON and OFF setting times"

    contents = [intro_text]

    # 1. Jos mail_report on LISTA (normaali skedule-raportti)
    if isinstance(mail_report, list):
        # Liitetään listan alkiot suoraan viestin sisältöön (kuten yagmail aiemminkin teki)
        contents.extend(mail_report)

    # 2. Jos mail_report on TIEDOSTOPOLKU (virhetilanteen lokitiedosto)
    else:
        report_path = Path(mail_report)
        if report_path.exists():
            contents.append(str(report_path))
        else:
            contents.append(f"Huom: Liitetiedostoa ({report_path.name}) ei löytynyt.")

    try:
        yag = yagmail.SMTP(
            user=g.MAIL_ADDRESS,
            password=g.email_password
        )
        yag.send(
            to=g.MAIL_ADDRESS,
            subject=subject,
            contents=contents
        )
        logger.info("Sähköposti lähetetty!")
    except Exception as mail_err:
        logger.error(f"Sähköpostin lähetys epäonnistui: {mail_err}")

def add_remaining_to_raw_lists(
    remaining: list[dict], on_list: list[list], off_list: list[list]
) -> tuple[list[list], list[list]]:
    """Converts 'remaining' events into ['hour', 'minute', 'WEEKDAY'] format

    and appends them to the unmerged on_list and off_list.
    """
    for event in remaining:
        dt = event["time"]
        entry = [str(dt.hour), str(dt.minute), WEEKDAYS[dt.weekday()]]

        if event["on"]:
            on_list.append(entry)
        else:
            off_list.append(entry)

    return on_list, off_list

def run_task(mode):
    time_now = dt.now().isoformat()
    print('Current ISO:', time_now)

    try:
        if not g.DEBUG_MODE:
            remaining = fetch_remaining_today_and_clear()
            #cleanup_old_schedules()
            #delete_schedules() # remove old schedules

        #puukko
        #mode = 'today'

        periods_sorted = get_price_data(time_now, mode)

        weekday_now = dt.now().weekday()
        print("weekday: {} {}".format(weekday_now,WEEKDAYS[weekday_now]))
        date_now = time_now.split("T")[0]
        print("date_now: %s\n" %date_now)

        if g.DAY_PRICE_ADD != 0:
            periods_sorted_with_day_night_prices = add_additional_price_data(periods_sorted)  # tässä lisätään yö ja päivätuntien erotus
            time_periods2add = pick_time_info_from_date(periods_sorted_with_day_night_prices, weekday_now, date_now)
        else:
            time_periods2add = pick_time_info_from_date(periods_sorted, weekday_now, date_now)

        #setup time lists for power on and off commands
        on_list, off_list = set_power_on_off_times(time_periods2add, g.CHEAPEST_PERIODS)

        # 1. Add today's remaining events into raw on_list and off_list
        if not g.DEBUG_MODE:
            on_list, off_list = add_remaining_to_raw_lists(remaining, on_list, off_list)

        #optimize lists: merge periods which are after each other
        opt_on_list, opt_off_list = merge_sequential_periods(on_list, off_list)

        mail_report = []
        #set POWER_ON schedules
        report = set_schedules_to_shelly(time_list=opt_on_list, switch_on=True) #'true'
        mail_report.append(report)
        print('')
        # set POWER_OFF schedules
        report = set_schedules_to_shelly(time_list=opt_off_list, switch_on=False) #'false'
        mail_report.append(report)

        #logger.info('Shelly schedules for day:\n')
        #logger.info(report)

        #1/0 #for test, generating error and traceback:)

        if g.USE_EMAIL:
            send_mail(mail_report)

        return True

    except Exception as e:
        # format_exc() hakee automaattisesti TÄYDELLISEN virhepinon ja vikarivin tekstinä
        error_stack = traceback.format_exc()
        # Kirjoitetaan lokiin sekä virheen syy (e) että täysi vikarivipolku
        logger.error(f"Tehtävä epäonnistui virheeseen: {e}\n{error_stack}")

        if g.USE_EMAIL:
            today_str = datetime.now().strftime("%Y-%m-%d")
            log_path = Path(BASE_DIR) / "logs" / f"loki_{today_str}.log"
            send_mail(log_path, is_error=True)

        return False

def run_scheduler():
    # Tracks the date for which the 14:15 run was scheduled
    target_date = datetime.now().date()

    print("Scheduler started. Monitoring time...")

    while True:
        now = datetime.now()
        current_date = now.date()

        # Define the target execution time (14:15) for the current target date
        target_time = datetime.combine(target_date, datetime.min.time()).replace(hour=14, minute=15)

        run_task_trigger = (now >= target_time) or g.DEBUG_MODE #TARKISTETAAN AJETAANKO TEHTÄVÄ (Portinvartija)

        if run_task_trigger:
            mode = "today" #MÄÄRITETÄÄN MODE (Oletuksena "today")
            if now >= target_time:
                # Jos kello on yli, katsotaan vaatiiko normaalitila saman päivän
                if g.DEBUG_MODE or (current_date == target_date):
                    mode = "tomorrow"

            if run_task(mode):
                if g.DEBUG_MODE:
                    logger.info(f"Task successfully completed. Exit is done in debug mode.")
                    sys.exit()
                else:
                    logger.info(f"Task successfully completed for {target_date}! Moving to the next day.")

                # Advance target date to tomorrow and calculate the next 14:15 window
                target_date = current_date + timedelta(days=1)
                next_target = datetime.combine(target_date, datetime.min.time()).replace(hour=14, minute=15)
                wait_time = (next_target - datetime.now()).total_seconds()

                if wait_time > 0:
                    time.sleep(wait_time)
            else:
                print("Task failed. Retrying in 15 minutes.")
                time.sleep(15 * 60)  # Sleep for 15 minutes
        else:
            # It's before 14:15 of the target date, wait for a short period
            time.sleep(10)

def start_logger():
    # Tyhjennetään oletusasetukset, jotta voimme määrittää ne tarkasti
    logger.remove()

    # 1. Lisätään tulostus konsoliin (sisältää automaattiset värit)
    logger.add(sys.stdout, level="INFO")

    # 2. Varmistetaan logs-kansion olemassaolo projektin juuressa
    log_dir = os.path.join(BASE_DIR, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "loki_{time:YYYY-MM-DD}.log")

    # 3. Lisätään tulostus päiväkohtaiseen tiedostoon logs-kansiossa
    logger.add(
        log_path,
        rotation="00:00",
        retention="30 days",
        level="INFO",
        encoding="utf-8",
    )

    logger.info("Tulostukset menee sekä konsoliin että päivän tiedostoon!")

if __name__ == "__main__":

    from datetime import datetime, timedelta
    import time

    start_logger()
    run_scheduler()
