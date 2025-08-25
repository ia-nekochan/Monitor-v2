from base64 import encode
import subprocess
import sys
import os

required_packages = [
    'cryptography',
    'mss',
    'pygame' 
]


installed = False
blocked = False


def install(package):
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', package])


for package in required_packages:
    try:
        __import__(package)
    except:
        install(package)

        installed = True

if installed is True:
    os.execv(sys.executable, [sys.executable] + sys.argv)

import shutil
import asyncio
import zipfile
from datetime import datetime
from cryptography.fernet import Fernet
import hashlib
import json
import zlib
import mss
import xml.etree.ElementTree as ET
import re


def check_install():
    xinitrc_old_path = "/home/profex/.xinitrc_old"
    xinitrc_path = "/home/profex/.xinitrc"
    python_command = f"python3 {os.path.join(os.getcwd(), sys.argv[0])} &"

    if os.path.exists(xinitrc_old_path):
        return

    shutil.copy(xinitrc_path, xinitrc_old_path)

    with open(xinitrc_path, 'r') as file:
        lines = file.readlines()

    for line in lines:
        if line.strip() == python_command:
            return

    for i, line in enumerate(lines):
        if line.strip() == "cd /home/profex/":
            lines.insert(i + 1, f"{python_command}\n")
            break

    with open(xinitrc_path, 'w') as file:
        file.writelines(lines)


check_install()

port = 65432

folder_profex = "/home/profex"

log_arhiv = "/bin/Profex/log"
log = "/bin/Profex"

settings_dirs = ['/bin/replicator', '/bin/Profex/scripts', '/bin/Profex']
dir_db = "/bin/db"

key = b'8gGD0x1gP0mLA2SOmH4FO8QsQ3A5AXRlB71XZBKnqjA='


class ListenAttemptClose:
    pass


class ListenWriterError:
    pass


class Session():
    def __init__(self, reader, writer):
        self.reader = reader
        self.writer = writer

        asyncio.ensure_future(self.identyfity())

    async def identyfity(self):
        try:
            response = await self.listen()

            if response == "monitoring":
                await self.monitoring()
            elif response == "owner":
                self.Owner = Owner(self)
            elif response == "user":
                self.User = User(self)
        except:
            await self.close()
        finally:
            os.system('sudo -k')


    async def monitoring(self):
        self.writer.write(b'pong\n')
        await self.writer.drain()

        await asyncio.sleep(5)

        while True:
            response = await self.listen()

            if response == "ping" or response == "adjustment":
                self.writer.write(b'pong\n')
                await self.writer.drain()
            elif response == "error":
                self.writer.write(b'adjustment\n')
                await self.writer.drain()
            elif not response:
                self.writer.write(b'error\n')
                await self.writer.drain()

            await asyncio.sleep(5)

    async def listen(self, expected=None, decode=True):
        if self.writer:
            attempt = 0

            while attempt < 3:
                try:
                    response = await asyncio.wait_for(self.reader.readline(), timeout=60)

                    if not response or (expected is not None and response.decode().strip() != expected):
                        attempt += 1
                        continue

                    break

                except:
                    attempt += 1
                    continue

            if attempt >= 3:
                raise ListenAttemptClose

            if decode:
                return response.decode().strip()
            else:
                return response
        else:
            raise ListenWriterError

    async def get_data(self):
        if self.writer:
            await self.try_out()

            full_data = b''
            while True:
                try:
                    data = await asyncio.wait_for(self.reader.read(1024), timeout=1)
                except:
                    break

                full_data += data

            if not full_data:
                raise

            return full_data

        else:
            raise

    async def send(self, data):
        if self.writer:
            data = zlib.compress(data)

            await self.try_out()

            try:
                self.writer.write(data)
                await self.writer.drain()

            except:
                raise

        else:
            raise

    async def try_out(self):
        try:
            self.writer.write(b"read\n")
            await self.writer.drain()
        except:
            raise

        response = await self.listen(expected="ok")

    async def close(self):
        if self.writer:
            self.writer.close()

        self.User = None
        self.Owner = None

        self.writer = None
        self.reader = None


class Owner():
    def __init__(self, session):
        global key

        self.cipher = Fernet(key)
        self.session = session

        self.owner_commands = {}
        self.owner_commands["post"] = self.post

        asyncio.ensure_future(self.init_accses())

    async def init_accses(self):
        self.password = await self.session.listen(decode=False)

        accses = await self.consol('ls', await self.decrypt())
        if accses is True:
            self.session.writer.write(b'success\n')
        else:
            self.session.writer.write(b'denide\n')
            return

        await self.session.writer.drain()
        await self.expectation()

    async def decrypt(self):
        passw = self.cipher.decrypt(self.password.strip()).decode()

        return passw

    async def consol(self, arg, password):
        command = ['sudo', '-S', arg]

        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True
        )

        try:
            if password:
                stdout, stderr = process.communicate(input=f"{password}\n", timeout=1)

            if process.returncode == 0:
                process.kill()
                return True
        except:
            process.kill()
            return False

    async def expectation(self):
        response = await self.session.listen()
        command_func = self.owner_commands.get(response, self.unknown_command)

        await command_func()

    async def post(self):
        async def reboot():
            self.session.writer.write(b'block\n')
            await self.session.writer.drain()

            await self.session.try_out()

            os.system("killall start")

            await asyncio.sleep(10)

            await self.consol('reboot', await self.decrypt())

        async def update():
            file_data = await self.session.get_data()

            await self.session.try_out()

            os.remove(os.path.join(os.getcwd(), sys.argv[0]))
            with open(os.path.join(os.getcwd(), sys.argv[0]), 'wb') as file:
                file.write(file_data)

            os.execv(sys.executable, [sys.executable] + sys.argv)

        async def repair_db():
            file_data = await self.session.get_data()

            db_dir = folder_profex + dir_db
            identyfity = 'pos_client.fdb'

            shutil.copy(os.path.join(db_dir, identyfity),
                        os.path.join(db_dir, datetime.now().strftime('%Y-%m-%d') + "-" + identyfity))

            with open(os.path.join(db_dir, identyfity), 'wb') as file:
                file.write(file_data)

            await reboot()

        async def periphery_info():
            data = await self.session.get_data()

            with open(os.path.join(os.getcwd(), 'info.ini'), 'w', encoding='utf-8') as file:
                file.write(data.decode())

            await self.session.try_out()
        
        async def blocking():
            global blocked

            code = """
import pygame
import sys

pygame.init()

screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)

WHITE = (255, 255, 255)
RED = (255, 0, 0)

font = pygame.font.SysFont(None, 120)
font_sattel = pygame.font.SysFont(None, 80)

text_original = font.render("Йде технічна робота!!!", True, RED)
text_rect_original = text_original.get_rect(center=screen.get_rect().center)

new_lines = ["", "Каса тимчасово не працює", "Не перезавантажуйте пристрій"]

text_new_lines = [font_sattel.render(line, True, RED) for line in new_lines]

while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

    screen.fill(WHITE)

    total_text_height = text_original.get_height() + sum(text.get_height() for text in text_new_lines)

    total_rect_height = 0
    screen_center = screen.get_rect().center
    screen_center = (screen_center[0], screen_center[1] - total_text_height // 2)
      
    screen.blit(text_original, (screen_center[0] - text_original.get_width() // 2, screen_center[1] + total_rect_height))
    total_rect_height += text_original.get_height()

    for text_surface in text_new_lines:
        screen.blit(text_surface, (screen_center[0] - text_surface.get_width() // 2, screen_center[1] + total_rect_height))
        total_rect_height += text_surface.get_height()

    pygame.display.flip()
                """
            
            with open("wait.py", "w", encoding="utf-8") as f:
                f.write(code)

            if blocked == False:
                self.session.writer.write(b'block\n')
                await self.session.writer.drain()

                os.system(f'python3 {os.path.join(os.getcwd(), "wait.py")} &')
                blocked = True
                       
            else:
                await reboot()

        owner_commands_post = {}
        owner_commands_post['reboot'] = reboot
        owner_commands_post['update'] = update
        owner_commands_post['repair_db'] = repair_db
        owner_commands_post['periphery_info'] = periphery_info
        owner_commands_post['blocking'] = blocking

        response = await self.session.listen()
        command_func = owner_commands_post.get(response, self.unknown_command)
        await command_func()

    async def unknown_command(self):
        await self.session.send('404 - Команда не знайдена!'.encode())


class User:
    def __init__(self, session):
        self.session = session
        asyncio.ensure_future(self.expectation())

        self.user_commands = {}
        self.user_commands["get"] = self.get
        self.user_commands["post"] = self.post

    async def expectation(self):
        response = await self.session.listen()
        command_func = self.user_commands.get(response, self.unknown_command)
        await command_func()

    async def get(self):
        async def info():
            global folder_profex
            global log_arhiv
            global log
            global dir_db

            async def search_logs_in_folders():
                arhiv_dir = folder_profex + log_arhiv
                log_dir = folder_profex + log
                identyfity = 'ARMCore_'

                logs_in_log_dir = []
                monos = []
                for filename in os.listdir(log_dir):
                    if identyfity in filename:
                        logs_in_log_dir.append(filename.strip(".log"))
                    if "mono" in filename:
                        monos.append(filename.strip(".blob"))

                async def search_logs_in_zips():
                    logs_in_arhiv_dir = []
                    for filename in os.listdir(arhiv_dir):
                        if identyfity in filename:
                            logs_in_arhiv_dir.append(filename.strip(".log"))

                    for filename in os.listdir(arhiv_dir):
                        try:
                            if filename.endswith('.zip'):
                                with zipfile.ZipFile(os.path.join(arhiv_dir, filename), 'r') as zip_file:
                                    for filename_in_zip_file in zip_file.namelist():
                                        if identyfity in filename_in_zip_file:
                                            logs_in_arhiv_dir.append(filename_in_zip_file.strip("../log"))
                        except:
                            continue

                    return logs_in_arhiv_dir

                return logs_in_log_dir, await search_logs_in_zips(), monos

            async def calculate_size_base():
                db_dir = folder_profex + dir_db
                identyfity = 'pos_client.fdb'

                size_db = round(os.path.getsize(os.path.join(db_dir, identyfity)) / (1024 ** 2), 2)

                return size_db

            async def calculate_self_version():
                hash_sha256 = hashlib.sha256()
                with open(os.path.join(os.getcwd(), sys.argv[0]), 'rb') as file:
                    data = file.read()
                    hash_sha256.update(data)

                return hash_sha256.hexdigest()[:6]

            async def get_exellio_serial():
                global folder_profex
                global settings_dirs

                identyfity = "scripts.log"

                for setting_dir in settings_dirs:
                    folder = folder_profex + setting_dir
                    for filename in os.listdir(folder):
                        if identyfity in filename:
                            file_path = os.path.join(folder, filename)

                            with open(file_path, 'r') as file:
                                lines = file.readlines()

                            for line in lines:
                                if "Функція перевірки ліцензії, key:" in line:
                                    return line.rsplit(':', 1)[1].strip()
            
            async def get_profex_ver():
                global folder_profex
                global log

                work_dir = folder_profex + log

                for filename in os.listdir(work_dir):
                    if 'ARMCore_' in filename:
                        with open(os.path.join(work_dir, filename), 'r', encoding='utf-8') as file:
                            while True:
                                line = file.readline()
                                if "Программа запущена. Версия ПО" in line:
                                    profex_ver = re.search(r'Версия ПО (\d+\.\d+\.\d+\.\d+)', line)

                                    return profex_ver.group(1)                                

            tasks = [search_logs_in_folders(), calculate_self_version(), calculate_size_base(), get_exellio_serial(), get_profex_ver()]
            results = await asyncio.gather(*tasks)

            logs_in_log_dir, logs_in_arhiv_dir, monos = results[0]
            self_version = results[1]
            size_db = results[2]
            exellio_serial = results[3]
            profex_ver = results[4]

            packeg = {}
            packeg["logs_in_log_dir"] = logs_in_log_dir
            packeg["logs_in_arhiv_dir"] = logs_in_arhiv_dir
            packeg["monos"] = monos
            packeg["self_version"] = self_version
            packeg["size_db"] = size_db
            packeg["exellio_serial"] = exellio_serial
            packeg["profex_ver"] = profex_ver

            data_packeg = json.dumps(packeg, indent=4).encode()

            await self.session.send(data_packeg)

        async def log():
            global folder_profex
            global log_arhiv
            global log

            arhiv_dir = folder_profex + log_arhiv
            log_dir = folder_profex + log

            identyfity = await self.session.listen()

            async def search_log_in_folders():
                for filename in os.listdir(log_dir):
                    if identyfity in filename:
                        file_path = os.path.join(log_dir, filename)

                        return file_path

                for filename in os.listdir(arhiv_dir):
                    if identyfity in filename:
                        file_path = os.path.join(arhiv_dir, filename)

                        return file_path

                for filename in os.listdir(arhiv_dir):
                    try:
                        if filename.endswith('.zip'):
                            with zipfile.ZipFile(os.path.join(arhiv_dir, filename), 'r') as zip_file:
                                for filename_in_zip_file in zip_file.namelist():
                                    if identyfity in filename_in_zip_file:
                                        zip_file.extract(filename_in_zip_file, os.getcwd())
                                        file_path = os.path.join(f"{os.getcwd()}", filename_in_zip_file.strip("../"))

                                        return file_path

                    except:
                        continue

                return None

            file_path = await search_log_in_folders()

            if file_path is None:
                await self.session.send('404 - Файл не знайден!'.encode())
                return

            with open(file_path, 'rb') as file:
                file_data = file.read()

            await self.session.send(file_data)

            if os.path.exists(os.path.join(os.getcwd() + "/log", os.path.basename(file_path))):
                os.remove(file_path)

        async def settings():
            global folder_profex
            global settings_dirs

            identyfity = await self.session.listen()

            for setting_dir in settings_dirs:
                folder = folder_profex + setting_dir
                for filename in os.listdir(folder):
                    if identyfity in filename:
                        file_path = os.path.join(folder, filename)

                        with open(file_path, 'rb') as file:
                            file_data = file.read()

                        await self.session.send(file_data)

                        return

            await self.session.send('404 - Файл не знайден!'.encode())

        async def response_self_os():
            if os.name == 'nt':
                self.session.writer.write(b'Windows\n')
            else:
                self.session.writer.write(b'Linux\n')

            await self.session.writer.drain()

        async def take_screenshot():
            with mss.mss() as sct:
                raw = sct.grab(sct.monitors[0])

            size_info = f"{raw.width},{raw.height}\n".encode()

            self.session.writer.write(size_info)
            await self.session.writer.drain()

            await self.session.send(raw.rgb)

        async def periphery_info():
            if not os.path.exists(os.path.join(os.getcwd(), 'info.ini')):
                data = ""

            else:
                with open(os.path.join(os.getcwd(), 'info.ini'), 'r', encoding='utf-8') as file:
                    data = file.read()

            global folder_profex
            global log

            folder = folder_profex + log
            identyfity = 'equipment.xml'

            with open(os.path.join(folder, identyfity), 'rb') as file:
                binary_content = file.read()
                xml_content = binary_content.decode()

                tree = ET.ElementTree(ET.fromstring(xml_content))

            root = tree.getroot()

            data += root.find(".//equipment[type='Ingenico']/port").text

            await self.session.send(data.encode())

        user_commands_get = {}
        user_commands_get['info'] = info
        user_commands_get['log'] = log
        user_commands_get['settings'] = settings
        user_commands_get['os'] = response_self_os
        user_commands_get['screenshot'] = take_screenshot
        user_commands_get['periphery_info'] = periphery_info

        response = await self.session.listen()
        command_func = user_commands_get.get(response, self.unknown_command)
        await command_func()
    
    async def post(self):

        async def restore_music():
            os.system('mpc stop')
            os.system('mpc start') 

        user_commands_post = {}
        user_commands_post['restore_music'] = restore_music

        response = await self.session.listen()
        command_func = user_commands_post.get(response, self.unknown_command)
        await command_func()

    async def unknown_command(self):
        await self.session.send('404 - Команда не знайдена!'.encode())


class Server():
    def __init__(self, port):
        self.port = port

    async def menedger_connection(self, reader, writer):
        session = Session(reader, writer)

    async def run(self):
        self.server = await asyncio.start_server(
            self.menedger_connection, '0.0.0.0', self.port
        )
        addr = self.server.sockets[0].getsockname()


if __name__ == "__main__":
    server = Server(port)
    loop = asyncio.get_event_loop()

    try:
        loop.run_until_complete(server.run())
        loop.run_forever()
    except:
        pass

    finally:
        os.execv(sys.executable, [sys.executable] + sys.argv)