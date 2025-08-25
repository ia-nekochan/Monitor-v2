import asyncio
import os
import re
import tempfile
import zlib

from PySide6.QtCore import QObject, Signal, QThread, Slot
from cryptography.fernet import Fernet

import logining
from config import Configurations

class Try_OutSendingError(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(self.message)


class ListenAttemptClose(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(self.message)


class ListenWriterError(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(self.message)


class Get_DataEmptyResponse(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(self.message)


class Get_DataWriterError(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(self.message)


class SendingError(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(self.message)


class SendWriterError(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(self.message)


class Session():
    def __init__(self, ip):
        self.writer = None
        self.reader = None

        self.ip = ip
        self.port = 65432

    async def run(self):
        attempt = 0

        while attempt < 3:
            try:
                self.reader, self.writer = await asyncio.wait_for(asyncio.open_connection(self.ip, self.port),
                                                                  timeout=3)
            except:
                attempt += 1
                continue

            return

        raise ConnectionError("Помилка підключення!")

    async def listen(self, expected=None, decode=True):
        if self.writer:
            attempt = 0

            while attempt < 3:
               response = await asyncio.wait_for(self.reader.readline(), timeout=60)

               if not response or (expected is not None and response.decode().strip() != expected):
                    attempt += 1
                    continue

               break

            if attempt >= 3:
                raise ListenAttemptClose("Немає відповіді!")

            if decode:
                return response.decode().strip()
            else:
                return response
        else:
            raise ListenWriterError("З'єднання неочікувано розірвалося")

    async def get_data(self):
        if self.writer:
            await self.try_out()

            full_data = b''
            while True:
                try:
                    data = await asyncio.wait_for(self.reader.read(8192), timeout=1)
                except:
                    break

                full_data += data

            if not full_data:
                raise Get_DataEmptyResponse("Отримана пуста відповідь...")

            return zlib.decompress(full_data)

        else:
            raise Get_DataWriterError("З'єднання неочікувано розірвалося")

    async def send(self, data):
        if self.writer:
            await self.try_out()

            try:
                self.writer.write(data)
                await self.writer.drain()

            except:
                raise SendingError("Помилка відправлення")

        else:
            raise SendWriterError("З'єднання неочікувано розірвалося")

    async def try_out(self):
        response = await self.listen(expected="read")

        try:
            self.writer.write(b"ok\n")
            await self.writer.drain()
        except:
            raise Try_OutSendingError("Невдалося з'єднатися з сервером")

    async def close(self):
        try:
            self.writer.close()
        except:
            pass

        self.writer = None
        self.reader = None


class Container():
    pass


class WorkerSignals(QObject):
    done = Signal(object)
    error = Signal(str)
    clear = Signal(object)


class DeviceMonitor(QThread):
    device_lost = Signal(object)
    device_update_status = Signal(object)

    def __init__(self, list_device_widget):
        super().__init__()
        self.list_device_widget = list_device_widget

    def run(self):
        asyncio.run(self.handler())

    async def handler(self):
        while True:
            for index in range(self.list_device_widget.count()):
                device = self.list_device_widget.item(index)

                if device.watching is None:
                    asyncio.create_task(self.handshake(device))
                    device.watching = True

            await asyncio.sleep(10)

    async def handshake(self, device):
        while device.watching:
            try:
                session = Session(device.ip)
                await session.run()

                await self.watch(session, device)

            except Exception as e:
                if device.status == "online" or device.status == "waiting":
                    self.device_lost.emit(device)
                    logining.write(f'Пристрій {device.ip} перестав відповідати! - {device.name}')
                
                device.status = "offline"
                self.device_update_status.emit(device)

            finally:
                await session.close()
                session = None

                await asyncio.sleep(15)

    async def watch(self, session, device):
        device.status = "online"
        self.device_update_status.emit(device)
        
        logining.write(f'Пристрій {device.ip} успішне підключення! - {device.name}')

        session.writer.write(b'monitoring\n')
        await session.writer.drain()

        while device.watching:
            response = await session.listen(decode=True)

            if response == "pong" or response == "adjustment":
                session.writer.write(b'ping\n')
            elif response == "error":
                session.writer.write(b'adjustment\n')
            elif not response:
                session.writer.write(b'error\n')

            await session.writer.drain()
            await asyncio.sleep(5)


class AccessDenied(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(self.message)


class IOThread(QThread):
    def __init__(self, ip, str_task, **kwargs):
        super().__init__()

        self.session = Session(ip)

        self.signals = WorkerSignals()
        self.container = Container()

        self.str_task = str_task
        self.kwargs = kwargs

    def run(self):
        try:
            if 'password' in self.kwargs:
                asyncio.run(self.access(self.kwargs.get('password')))
                return

            task = getattr(self, self.str_task)
            asyncio.run(task(**self.kwargs))
        except Exception as e:
            self.signals.error.emit(str(e))
        finally:
            self.signals.clear.emit(self)

    async def download_info(self):
        await self.session.run()

        self.session.writer.write(b'user\nget\ninfo\n')
        await self.session.writer.drain()

        self.container.raw_data = await self.session.get_data()

        self.signals.done.emit(self.container)

        await self.session.close()

    async def download_log(self, log_file):
        await self.session.run()

        self.session.writer.write(f"user\nget\nlog\n{log_file}\n".encode())
        await self.session.writer.drain()

        data = await self.session.get_data()
        await self.session.close()

        with open(os.path.join(tempfile.gettempdir(), log_file), "wb") as file:
            file.write(data)

        # Фильтруем
        data = data.decode(errors='ignore')

        lines = data.splitlines()
        filters_line = Configurations().get_filters()

        total_lines = len(lines)
        if total_lines <= 10:
            self.container.text = data
            self.container.end = True

            self.signals.done.emit(self.container)
            return

        log_for_preview = ""
        list_checks = []

        device_rebooted = -1
        rebooted_positions_in_log = []

        index_filtered_line = 0

        SYN = 0
        last_line = None

        for line in lines:
            if 'SYN 16' in line and 'SYN 16' in last_line:
                SYN += 1

            elif SYN >= 20:
                index_filtered_line += 3
                log_for_preview += "\n" + '------ЗНАЙДЕН ЦИКЛ СИНХРОНІЗАЦІЇ------' + "\n\n"

                SYN = 0

            elif not 'SYN 16' in line:
                SYN = 0

            last_line = line

            if any(filter_line in line for filter_line in filters_line):
                continue

            if "Конструктор чека" in line:
                line = "\n" + "\n" + line
                index_filtered_line += 2

            if "Початок запуску програми" in line:
                device_rebooted += 1
                rebooted_positions_in_log.append(index_filtered_line)

            if "Сума отримана від клієнта-" in line:
                pattern = r'(\d{2}\.\d{2}\.\d{4} \d{1,2}:\d{2}:\d{2}\.\d{1,3}): Чек №(\d+)\. Загальна сума: ([\d,]+грн)\. Z-звіт \d+\.\s*Сплачено готівкою: ([\d,]+грн)\. Сплачено картою: ([\d,]+грн)\. Решта ([\d,]+грн)\. Сума отримана від клієнта-([\d,]+грн)'

                match = re.search(pattern, line)

                if match:
                    date_time = match.group(1)
                    checks_number = match.group(2)
                    total_sum = match.group(3)
                    cash_paid = match.group(4)
                    card_paid = match.group(5)
                    remainder = match.group(6)
                    amount_received = match.group(7)

                    list_checks.append((index_filtered_line, checks_number, total_sum))

            index_filtered_line += 1
            log_for_preview += line + "\n"

        if device_rebooted < 0:
            device_rebooted = 0

        if not len(rebooted_positions_in_log) == 1:
            del rebooted_positions_in_log[0]

        self.container.str_device_rebooted = str(device_rebooted)
        self.container.rebooted_positions_in_log = list(reversed(rebooted_positions_in_log))

        self.container.list_checks = list(reversed(list_checks))

        self.container.text = log_for_preview
        self.container.end = True

        self.signals.done.emit(self.container)

    async def download_screenshot(self):
        await self.session.run()

        self.session.writer.write(b'user\nget\nscreenshot\n')
        await self.session.writer.drain()

        size = await self.session.listen()
        width, height = map(int, size.split(','))

        rgb = await self.session.get_data()

        await self.session.close()

        self.container.width = width
        self.container.height = height
        self.container.rgb = rgb

        self.signals.done.emit(self.container)

    async def download_text_file(self, text_file):
        await self.session.run()

        self.session.writer.write(f"user\nget\nsettings\n{text_file}\n".encode())
        await self.session.writer.drain()

        data = await self.session.get_data()
        await self.session.close()

        with open(os.path.join(tempfile.gettempdir(), text_file), "wb") as file:
            file.write(data)

        self.container.text = data.decode(errors='ignore')
        self.container.end = True

        self.signals.done.emit(self.container)

    async def get_periphery(self):
        await self.session.run()

        self.session.writer.write(b"user\nget\nperiphery_info\n")
        await self.session.writer.drain()

        data_info = await self.session.get_data()
        self.container.data_info = data_info.decode()

        self.signals.done.emit(self.container)

        await self.session.close()

    # -----------------------------------------------
    # Повышенный доступ
    async def access(self, password):
        key = b'8gGD0x1gP0mLA2SOmH4FO8QsQ3A5AXRlB71XZBKnqjA='

        cipher = Fernet(key)
        password = cipher.encrypt(password.encode())

        await self.session.run()

        self.session.writer.write(b"owner\n" + password + b"\n")
        await self.session.writer.drain()

        response = await self.session.listen()
        if response != "success":
            raise AccessDenied("Доступ закритий!")

        task = getattr(self, self.str_task)
        await task(**self.kwargs)

    async def reboot(self, password):
        self.session.writer.write(b"post\nreboot\n")
        await self.session.writer.drain()

        await self.session.try_out()        

        self.container.message = 'Доступ наданий\nПристрій перезавантажується...'
        self.signals.done.emit(self.container)

        await asyncio.sleep(10)

        await self.session.close()

    async def update_serv(self, path, password):
        self.session.writer.write(b"post\nupdate\n")
        await self.session.writer.drain()

        with open(path, 'rb') as file:
            data_file = file.read()

        await self.session.send(data_file)

        await self.session.try_out()

        await self.session.close()

        self.container.message = 'Доступ наданий\nОновлення в процесі...'
        self.signals.done.emit(self.container)

    async def repair_device_db(self, path, password):
        self.session.writer.write(b"post\nrepair_db\n")
        await self.session.writer.drain()

        with open(path, 'rb') as file:
            data_file = file.read()

        await self.session.send(data_file)

        await self.session.try_out()

        await self.session.close()

        self.container.message = 'Доступ наданий\nПідміна файлу в процесі...'
        self.signals.done.emit(self.container)

    async def edit_periphery(self, password, data_info):
        self.session.writer.write(b"post\nperiphery_info\n")
        await self.session.writer.drain()

        await self.session.send(data_info)

        await self.session.try_out()

        self.container.message = 'Записано!'
        self.signals.done.emit(self.container)

        await self.session.close()

    async def blocking(self, password):
        self.session.writer.write(b"post\nblocking\n")
        await self.session.writer.drain()

        response = await self.session.listen()

        if response == "block":
            messege = 'Заблоковано'
        elif response == "unblock":
            messege = 'Розблоковано'
        else:
            raise Get_DataEmptyResponse("Отримана пуста відповідь...") 

        self.container.message = messege
        self.signals.done.emit(self.container)

        await self.session.close()