import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import platform
import subprocess
import os
import json
from datetime import datetime

try:
    import psutil
except ImportError:
    raise SystemExit("Нужна библиотека psutil. Установите командой: pip install psutil")


def run_wmic(command: str):
    try:
        result = subprocess.check_output(
            command,
            shell=True,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="ignore"
        )
        lines = [line.strip() for line in result.splitlines() if line.strip()]
        return lines
    except Exception:
        return []


def bytes_to_gb(value):
    return round(value / (1024 ** 3), 2)


def bytes_to_mb(value):
    return round(value / (1024 ** 2), 2)


def get_cpu_name():
    lines = run_wmic("wmic cpu get Name")
    lines = [x for x in lines if x.lower() != "name"]
    return lines[0] if lines else platform.processor() or "Не определено"


def get_motherboard():
    manufacturer = run_wmic("wmic baseboard get Manufacturer")
    product = run_wmic("wmic baseboard get Product")

    manufacturer = [x for x in manufacturer if x.lower() != "manufacturer"]
    product = [x for x in product if x.lower() != "product"]

    man = manufacturer[0] if manufacturer else "Не определено"
    prod = product[0] if product else "Не определено"
    return f"{man} {prod}"


def get_gpu_info():
    lines = run_wmic("wmic path win32_VideoController get Name,AdapterRAM")
    cleaned = []
    for line in lines:
        low = line.lower()
        if "name" in low and "adapterram" in low:
            continue
        if line:
            cleaned.append(line)

    gpus = []
    # WMIC columns are annoying, parse from the end where RAM is numeric
    for line in cleaned:
        parts = line.rsplit(" ", 1)
        if len(parts) == 2 and parts[1].isdigit():
            name = parts[0].strip()
            ram = parts[1].strip()
            ram_gb = round(int(ram) / (1024 ** 3), 2) if ram.isdigit() else None
            if ram_gb is not None and ram_gb > 0:
                gpus.append(f"{name} ({ram_gb} ГБ)")
            else:
                gpus.append(name)
        else:
            gpus.append(line.strip())

    return gpus if gpus else ["Не удалось определить видеокарту"]


def get_ram_modules():
    lines = run_wmic("wmic memorychip get Capacity,Speed,Manufacturer,PartNumber")
    modules = []
    for line in lines:
        low = line.lower()
        if "capacity" in low and "speed" in low:
            continue
        parts = line.split()
        if not parts:
            continue

        # Capacity is numeric, speed is usually numeric near the end
        capacity = None
        speed = None
        for p in parts:
            if p.isdigit() and capacity is None:
                capacity = p
            elif p.isdigit():
                speed = p

        if capacity:
            size_gb = round(int(capacity) / (1024 ** 3), 2)
            modules.append(f"{size_gb} ГБ, {speed or 'неизвестно'} МГц")

    return modules


def get_disk_models():
    lines = run_wmic("wmic diskdrive get Model,Size,MediaType")
    disks = []
    for line in lines:
        low = line.lower()
        if "model" in low and "size" in low:
            continue
        if not line.strip():
            continue

        parts = line.rsplit(" ", 2)
        if len(parts) == 3 and parts[2].isdigit():
            model = parts[0].strip()
            media_type = parts[1].strip()
            size = parts[2].strip()
            size_gb = round(int(size) / (1024 ** 3), 2)
            disks.append(f"{model} | {media_type} | {size_gb} ГБ")
        else:
            disks.append(line.strip())

    return disks


def collect_info():
    vm = psutil.virtual_memory()

    data = {
        "Дата_сбора": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Имя_компьютера": platform.node(),
        "ОС": f"{platform.system()} {platform.release()}",
        "Версия_ОС": platform.version(),
        "Архитектура": platform.machine(),
        "Процессор": get_cpu_name(),
        "Физические_ядра": psutil.cpu_count(logical=False),
        "Логические_ядра": psutil.cpu_count(logical=True),
        "Частота_CPU_МГц": round(psutil.cpu_freq().current, 2) if psutil.cpu_freq() else "Не определено",
        "Материнская_плата": get_motherboard(),
        "ОЗУ_всего_ГБ": bytes_to_gb(vm.total),
        "ОЗУ_доступно_ГБ": bytes_to_gb(vm.available),
        "ОЗУ_используется_%": vm.percent,
        "Видеокарты": get_gpu_info(),
        "Модули_памяти": get_ram_modules(),
        "Физические_диски": get_disk_models(),
        "Логические_диски": [],
    }

    for part in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(part.mountpoint)
            data["Логические_диски"].append({
                "Диск": part.device,
                "Точка_монтирования": part.mountpoint,
                "Файловая_система": part.fstype,
                "Размер_ГБ": bytes_to_gb(usage.total),
                "Свободно_ГБ": bytes_to_gb(usage.free),
                "Занято_%": round((usage.used / usage.total) * 100, 2) if usage.total else 0
            })
        except Exception:
            pass

    return data


def format_text(data):
    lines = []
    lines.append("=" * 60)
    lines.append("ХАРАКТЕРИСТИКИ КОМПЬЮТЕРА")
    lines.append("=" * 60)
    lines.append(f"Дата сбора: {data['Дата_сбора']}")
    lines.append(f"Имя компьютера: {data['Имя_компьютера']}")
    lines.append(f"ОС: {data['ОС']}")
    lines.append(f"Версия ОС: {data['Версия_ОС']}")
    lines.append(f"Архитектура: {data['Архитектура']}")
    lines.append("")
    lines.append("ПРОЦЕССОР")
    lines.append("-" * 60)
    lines.append(f"Модель: {data['Процессор']}")
    lines.append(f"Физические ядра: {data['Физические_ядра']}")
    lines.append(f"Логические ядра: {data['Логические_ядра']}")
    lines.append(f"Текущая частота CPU: {data['Частота_CPU_МГц']} МГц")
    lines.append("")
    lines.append("МАТЕРИНСКАЯ ПЛАТА")
    lines.append("-" * 60)
    lines.append(data["Материнская_плата"])
    lines.append("")
    lines.append("ОПЕРАТИВНАЯ ПАМЯТЬ")
    lines.append("-" * 60)
    lines.append(f"Всего: {data['ОЗУ_всего_ГБ']} ГБ")
    lines.append(f"Доступно: {data['ОЗУ_доступно_ГБ']} ГБ")
    lines.append(f"Используется: {data['ОЗУ_используется_%']} %")
    if data["Модули_памяти"]:
        lines.append("Модули памяти:")
        for mod in data["Модули_памяти"]:
            lines.append(f"  - {mod}")
    lines.append("")
    lines.append("ВИДЕОКАРТЫ")
    lines.append("-" * 60)
    for gpu in data["Видеокарты"]:
        lines.append(f"  - {gpu}")
    lines.append("")
    lines.append("ФИЗИЧЕСКИЕ ДИСКИ")
    lines.append("-" * 60)
    for disk in data["Физические_диски"]:
        lines.append(f"  - {disk}")
    lines.append("")
    lines.append("ЛОГИЧЕСКИЕ ДИСКИ")
    lines.append("-" * 60)
    for disk in data["Логические_диски"]:
        lines.append(
            f"  - {disk['Диск']} | {disk['Файловая_система']} | "
            f"Размер: {disk['Размер_ГБ']} ГБ | Свободно: {disk['Свободно_ГБ']} ГБ | "
            f"Занято: {disk['Занято_%']} %"
        )
    return "\n".join(lines)


class App:
    def __init__(self, root):
        self.root = root
        self.root.title("Сведения о компьютере")
        self.root.geometry("900x650")
        self.root.minsize(760, 520)

        self.data = None

        main = ttk.Frame(root, padding=10)
        main.pack(fill="both", expand=True)

        top = ttk.Frame(main)
        top.pack(fill="x", pady=(0, 10))

        ttk.Label(top, text="Сбор характеристик ПК", font=("Segoe UI", 14, "bold")).pack(side="left")

        btns = ttk.Frame(main)
        btns.pack(fill="x", pady=(0, 10))

        ttk.Button(btns, text="Обновить", command=self.refresh).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="Сохранить TXT", command=self.save_txt).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="Сохранить JSON", command=self.save_json).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="Копировать", command=self.copy_text).pack(side="left")

        self.text = tk.Text(main, wrap="word", font=("Consolas", 10))
        self.text.pack(fill="both", expand=True)

        scrollbar = ttk.Scrollbar(self.text, command=self.text.yview)
        scrollbar.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=scrollbar.set)

        self.refresh()

    def refresh(self):
        self.text.delete("1.0", "end")
        self.text.insert("end", "Собираю данные...\n")
        self.root.update_idletasks()

        try:
            self.data = collect_info()
            output = format_text(self.data)
            self.text.delete("1.0", "end")
            self.text.insert("end", output)
        except Exception as e:
            self.text.delete("1.0", "end")
            self.text.insert("end", f"Ошибка при сборе данных:\n{e}")

    def save_txt(self):
        if not self.data:
            messagebox.showwarning("Нет данных", "Сначала нужно собрать данные.")
            return

        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Текстовый файл", "*.txt")],
            initialfile=f"pc_info_{platform.node()}.txt"
        )
        if not filename:
            return

        try:
            with open(filename, "w", encoding="utf-8") as f:
                f.write(format_text(self.data))
            messagebox.showinfo("Готово", f"Файл сохранён:\n{filename}")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def save_json(self):
        if not self.data:
            messagebox.showwarning("Нет данных", "Сначала нужно собрать данные.")
            return

        filename = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON файл", "*.json")],
            initialfile=f"pc_info_{platform.node()}.json"
        )
        if not filename:
            return

        try:
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            messagebox.showinfo("Готово", f"Файл сохранён:\n{filename}")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def copy_text(self):
        content = self.text.get("1.0", "end").strip()
        self.root.clipboard_clear()
        self.root.clipboard_append(content)
        self.root.update()
        messagebox.showinfo("Готово", "Текст скопирован в буфер обмена.")


if __name__ == "__main__":
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except Exception:
        pass
    app = App(root)
    root.mainloop()
