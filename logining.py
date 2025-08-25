import os
from datetime import datetime
from datetime import timedelta

log = None
log_dir = 'Logs'

last_writing_date = None


def create_log_file():
    global log, log_dir

    if not os.path.exists(log_dir):
        os.makedirs(log_dir)

    log_folder = os.path.join(log_dir, datetime.now().strftime('%Y-%m'))
    if not os.path.exists(log_folder):
        os.makedirs(log_folder)

    log_file_path = os.path.join(log_folder, datetime.now().strftime('%d.%m.%Y') + '.log')
    if os.path.exists(log_file_path):
        log = log_file_path

        reboot_line = f"\n\n----Завантаження програми----\n\n"
        with open(log_file_path, 'a') as file:
            file.write(reboot_line)

        return

    first_line = f"----Початок ініціалізації логування----\n\n"
    with open(log_file_path, 'w') as file:
        file.write(first_line)

    log = log_file_path


def write(text):
    global log, last_writing_date

    now = datetime.now()

    if now.day != last_writing_date or log is None:
        create_log_file()

    with open(log, 'a') as file:
        file.write(now.strftime('%d.%m %H:%M:%S') + ": " + text + "\n")

    last_writing_date = now.day


def clean_old_logs():
    global log_dir

    today = datetime.now().date()

    for dir_path, dir_names, file_names in os.walk(log_dir):
        for file_name in file_names:
            data_file = datetime.strptime(os.path.splitext(file_name)[0][-10:], '%Y-%m-%d').date()
            if (today - data_file) > timedelta(days=30):
                os.remove(os.path.join(dir_path, file_name))
                write(f"Був видалений старий .log - файл: {file_name}")

        for dir_name in dir_names:
            data_folder = datetime.strptime(dir_name, '%Y-%m').date()
            if (today - data_folder) > timedelta(days=30):
                os.rmdir(os.path.join(dir_path, dir_name))
