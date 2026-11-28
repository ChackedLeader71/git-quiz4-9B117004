"""提供 SQLite 書籍資料庫操作與 JSON 匯出工具函式。"""

import json
import sqlite3
from typing import Any


def connect_db(db_name: str = "books.db") -> sqlite3.Connection:
    """連接 SQLite 資料庫並建立 books 資料表。

    Args:
        db_name: 資料庫檔案名稱，預設為 "books.db"。

    Returns:
        已建立連線並設定 row_factory 的 sqlite3.Connection 物件。

    Raises:
        sqlite3.Error: 資料庫連線或建立資料表失敗時拋出。
    """
    conn = sqlite3.connect(db_name)
    conn.row_factory = sqlite3.Row
    with conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS books (
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                id TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                price INTEGER NOT NULL CHECK (price > 0),
                borrowed INTEGER NOT NULL DEFAULT 0 CHECK (borrowed IN (0, 1))
            )
            """
        )
    return conn


def count_books(conn: sqlite3.Connection) -> int:
    """查詢 books 資料表目前的書籍總筆數。

    Args:
        conn: 資料庫連線物件。

    Returns:
        資料表中的書籍筆數。

    Raises:
        sqlite3.Error: 查詢失敗時拋出。
    """
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) AS cnt FROM books")
    row = cursor.fetchone()
    return int(row["cnt"]) if row is not None else 0


def import_initial_books(conn: sqlite3.Connection, json_path: str = "books.json") -> int:
    """從 JSON 檔案讀取初始書籍資料並整批寫入 books 資料表。

    Args:
        conn: 資料庫連線物件。
        json_path: 初始 JSON 檔案路徑，預設為 "books.json"。

    Returns:
        成功匯入的書籍筆數。

    Raises:
        FileNotFoundError: 找不到 JSON 檔案時拋出。
        json.JSONDecodeError: JSON 格式錯誤時拋出。
        ValueError: JSON 結構或欄位不符合預期時拋出。
        sqlite3.Error: 資料庫寫入或交易失敗時拋出。
    """
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("books.json 根層級必須為陣列（list）。")

    rows_to_insert: list[tuple[str, str, str, int, int]] = []
    for item in data:
        if not isinstance(item, dict):
            raise ValueError("每筆書籍資料必須為物件（dict）。")
        book_id = str(item["id"])
        title = str(item["title"])
        author = str(item["author"])
        price = int(item["price"])
        borrowed_int = 1 if bool(item["borrowed"]) else 0
        if price <= 0:
            raise ValueError("初始書籍價格必須為大於 0 的整數。")
        rows_to_insert.append((book_id, title, author, price, borrowed_int))

    try:
        with conn:
            conn.executemany(
                """
                INSERT INTO books (id, title, author, price, borrowed)
                VALUES (?, ?, ?, ?, ?)
                """,
                rows_to_insert,
            )
        return len(rows_to_insert)
    except sqlite3.Error:
        conn.rollback()
        raise


def get_all_books(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """依 seq 由小到大查詢全部書籍。

    Args:
        conn: 資料庫連線物件。

    Returns:
        包含所有書籍資料列的 list。

    Raises:
        sqlite3.Error: 查詢失敗時拋出。
    """
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT seq, id, title, author, price, borrowed
        FROM books
        ORDER BY seq ASC
        """
    )
    return cursor.fetchall()


def add_book(
    conn: sqlite3.Connection,
    book_id: str,
    title: str,
    author: str,
    price: int,
) -> None:
    """新增一本書籍至 books 資料表（預設 borrowed 為 0，即未借出）。

    Args:
        conn: 資料庫連線物件。
        book_id: 書籍編號。
        title: 書名。
        author: 作者。
        price: 價格（正整數）。

    Raises:
        sqlite3.IntegrityError: 書籍編號重複或違反欄位約束時拋出。
        sqlite3.Error: 其他資料庫操作失敗時拋出。
    """
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO books (id, title, author, price, borrowed)
                VALUES (?, ?, ?, ?, 0)
                """,
                (book_id, title, author, price),
            )
    except sqlite3.Error:
        conn.rollback()
        raise


def search_books_by_title(conn: sqlite3.Connection, keyword: str) -> list[sqlite3.Row]:
    """依書名關鍵字使用 LIKE 查詢書籍，並依 seq 由小到大排序。

    Args:
        conn: 資料庫連線物件。
        keyword: 書名搜尋關鍵字。

    Returns:
        符合條件的書籍資料列 list。

    Raises:
        sqlite3.Error: 查詢失敗時拋出。
    """
    pattern = f"%{keyword}%"
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT seq, id, title, author, price, borrowed
        FROM books
        WHERE title LIKE ?
        ORDER BY seq ASC
        """,
        (pattern,),
    )
    return cursor.fetchall()


def toggle_borrow_status(conn: sqlite3.Connection, book_id: str) -> tuple[str, int] | None:
    """查詢指定書籍編號並切換借閱狀態（0 <-> 1）。

    Args:
        conn: 資料庫連線物件。
        book_id: 完整書籍編號（區分大小寫）。

    Returns:
        成功更新時回傳 `(title, new_borrowed)`；找不到該書籍編號時回傳 `None`。

    Raises:
        sqlite3.Error: 查詢或更新失敗時拋出。
    """
    cursor = conn.cursor()
    cursor.execute(
        "SELECT title, borrowed FROM books WHERE id = ?",
        (book_id,),
    )
    row = cursor.fetchone()
    if row is None:
        return None

    title = str(row["title"])
    current_borrowed = int(row["borrowed"])
    new_borrowed = 1 if current_borrowed == 0 else 0

    try:
        with conn:
            conn.execute(
                "UPDATE books SET borrowed = ? WHERE id = ?",
                (new_borrowed, book_id),
            )
        return title, new_borrowed
    except sqlite3.Error:
        conn.rollback()
        raise


def get_last_three_books(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """取得最後新增的最多 3 筆書籍，並依新增順序（由舊到新）排列。

    Args:
        conn: 資料庫連線物件。

    Returns:
        依 seq 由小到大排列的最多 3 筆書籍資料列 list。

    Raises:
        sqlite3.Error: 查詢失敗時拋出。
    """
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT seq, id, title, author, price, borrowed
        FROM books
        ORDER BY seq DESC
        LIMIT 3
        """
    )
    rows = cursor.fetchall()
    rows.reverse()
    return rows


def get_book_statistics(conn: sqlite3.Connection) -> dict[str, Any]:
    """使用 SQL 彙總函式統計全部書籍資訊。

    Args:
        conn: 資料庫連線物件。

    Returns:
        包含 `total_count`、`available_count`、`borrowed_count`、`total_price`、
        `average_price` 的字典。

    Raises:
        sqlite3.Error: 統計查詢失敗時拋出。
    """
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT
            COUNT(*) AS total_count,
            SUM(CASE WHEN borrowed = 0 THEN 1 ELSE 0 END) AS available_count,
            SUM(CASE WHEN borrowed = 1 THEN 1 ELSE 0 END) AS borrowed_count,
            SUM(price) AS total_price,
            AVG(price) AS average_price
        FROM books
        """
    )
    row = cursor.fetchone()
    total_count = int(row["total_count"]) if row and row["total_count"] is not None else 0
    if total_count == 0:
        return {
            "total_count": 0,
            "available_count": 0,
            "borrowed_count": 0,
            "total_price": 0,
            "average_price": None,
        }

    return {
        "total_count": total_count,
        "available_count": int(row["available_count"] or 0),
        "borrowed_count": int(row["borrowed_count"] or 0),
        "total_price": int(row["total_price"] or 0),
        "average_price": float(row["average_price"]) if row["average_price"] is not None else 0.0,
    }


def export_books_to_json(conn: sqlite3.Connection, output_path: str = "output.json") -> int:
    """從資料庫依 seq 由小到大查詢全部書籍並匯出至 JSON 檔案。

    Args:
        conn: 資料庫連線物件。
        output_path: 匯出 JSON 檔案名稱，預設為 "output.json"。

    Returns:
        匯出的書籍筆數。

    Raises:
        sqlite3.Error: 查詢資料庫失敗時拋出。
        OSError: 寫入 JSON 檔案失敗時拋出。
    """
    rows = get_all_books(conn)
    export_list: list[dict[str, Any]] = []
    for row in rows:
        export_list.append(
            {
                "id": str(row["id"]),
                "title": str(row["title"]),
                "author": str(row["author"]),
                "price": int(row["price"]),
                "borrowed": bool(int(row["borrowed"])),
            }
        )

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(export_list, f, ensure_ascii=False, indent=4)

    return len(export_list)
