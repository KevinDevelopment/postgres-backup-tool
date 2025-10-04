import datetime as dt
import os
import subprocess
import zlib
import zipfile
from pathlib import Path

PGUSER = os.getenv("PGUSER")
PGPASSWORD = os.getenv("PGPASSWORD")
PGHOST = os.getenv("PGHOST")
PGPORT = os.getenv("PGPORT")
PGDATABASE = os.getenv("PGDATABASE")
BACKUP_DIR = Path(os.getenv("BACKUP_DIR"))
REMOVE_SQL = os.getenv("REMOVE_SQL", "false").lower() == "true"

def compute_crc32(filepath: Path) -> str:
    """Calcula o CRC32 do arquivo para garantir integridade."""
    crc = 0
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            crc = zlib.crc32(chunk, crc)
    return "{:08x}".format(crc & 0xFFFFFFFF)


def create_backup():
    """Cria backup com pg_dump."""
    now = dt.datetime.now()

    if not BACKUP_DIR.exists():
        print(f"📁 Diretório '{BACKUP_DIR}' não existe. Criando...")
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    else:
        print(f"📂 Usando diretório existente: {BACKUP_DIR}")

    filepath = BACKUP_DIR / f"{PGDATABASE}-backup-{now:%Y-%m-%d-%H-%M}"

    cmd = [
        "pg_dump",
        "-h", PGHOST,
        "-p", str(PGPORT),
        "-U", PGUSER,
        "-d", PGDATABASE,
        "-f", str(filepath)
    ]

    print(f"\n🟡 Executando backup: {' '.join(cmd)}")
    env = os.environ.copy()
    env["PGPASSWORD"] = PGPASSWORD
    result = subprocess.run(cmd, env=env)

    if result.returncode != 0:
        raise RuntimeError("❌ Erro ao executar o pg_dump. Verifique host, porta, usuário e senha.")

    crc32 = compute_crc32(filepath)
    new_filepath = BACKUP_DIR / f"{filepath.name}[{crc32}].sql"
    filepath.rename(new_filepath)
    print(f"✅ Backup concluído: {new_filepath}")
    return new_filepath


def compress(filepath: Path, remove_original: bool = False):
    """Compacta com ZIP nativo (sem dependências externas)."""
    dest_filepath = filepath.with_suffix(".zip")
    print(f"\n🟢 Compactando arquivo: {filepath.name} → {dest_filepath.name}")

    try:
        with zipfile.ZipFile(dest_filepath, "w", zipfile.ZIP_DEFLATED) as zipf:
            zipf.write(filepath, arcname=filepath.name)
    except Exception as e:
        raise RuntimeError(f"❌ Erro ao compactar: {e}")

    if remove_original:
        filepath.unlink()
        print(f"🧹 Arquivo original removido: {filepath.name}")

    print(f"📦 Backup compactado: {dest_filepath.name}")
    return dest_filepath


def main():
    if not all([PGUSER, PGPASSWORD, PGDATABASE]):
        raise EnvironmentError("❌ Variáveis de ambiente obrigatórias ausentes (PGUSER, PGPASSWORD, PGDATABASE).")

    filepath = create_backup()
    compress(filepath, remove_original=REMOVE_SQL)


if __name__ == "__main__":
    main()
