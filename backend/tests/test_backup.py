import sqlite3

from app.services.backup import backup_sqlite, restore_sqlite


def test_backup_and_restore_round_trip_on_a_disposable_file(tmp_path):
    source = tmp_path / "shop.db"
    backup = tmp_path / "shop-backup.db"
    connection = sqlite3.connect(source)
    connection.execute("CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT)")
    connection.execute("INSERT INTO products (name) VALUES ('Cheeni')")
    connection.commit()
    connection.close()

    backup_sqlite(source, backup)
    connection = sqlite3.connect(source)
    connection.execute("UPDATE products SET name = 'Changed'")
    connection.commit()
    connection.close()

    restore_sqlite(backup, source)
    connection = sqlite3.connect(source)
    name = connection.execute("SELECT name FROM products").fetchone()[0]
    connection.close()
    assert name == "Cheeni"


def test_backup_refuses_to_overwrite_the_same_file(tmp_path):
    source = tmp_path / "shop.db"
    source.write_bytes(b"")
    try:
        backup_sqlite(source, source)
    except ValueError as exc:
        assert "different file" in str(exc)
    else:
        raise AssertionError("A backup must not replace its source.")
