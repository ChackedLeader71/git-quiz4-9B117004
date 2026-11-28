"""簡易書籍管理系統（SQLite 版）主程式。"""

import json
import sqlite3

from pkg.book_tools import (
    add_book,
    connect_db,
    count_books,
    export_books_to_json,
    get_all_books,
    get_book_statistics,
    get_last_three_books,
    import_initial_books,
    search_books_by_title,
    toggle_borrow_status,
)


def print_books_table(rows: list[sqlite3.Row]) -> None:
    """以整齊格式印出書籍清單。

    Args:
        rows: 書籍資料列 list。
    """
    print(f"{'編號':>4}  {'書籍編號':<8}  {'書名':<16}  {'作者':<10}  {'價格':>8}  {'狀態'}")
    for idx, row in enumerate(rows, start=1):
        status = "已借出" if int(row["borrowed"]) == 1 else "可借閱"
        price_str = f"{int(row['price']):,}"
        print(
            f"{idx:>4}  {str(row['id']):<8}  {str(row['title']):<16}  "
            f"{str(row['author']):<10}  {price_str:>8}  {status}"
        )


def handle_show_all(conn: sqlite3.Connection) -> None:
    """處理選項 1：顯示全部書籍。

    Args:
        conn: 資料庫連線物件。
    """
    try:
        rows = get_all_books(conn)
    except sqlite3.Error as exc:
        print(f"查詢全部書籍失敗：{exc}")
        return

    print("\n--- 全部書籍 ---")
    if not rows:
        print("目前沒有書籍資料")
        return
    print_books_table(rows)


def handle_add_book(conn: sqlite3.Connection) -> None:
    """處理選項 2：新增書籍。

    Args:
        conn: 資料庫連線物件。
    """
    while True:
        book_id = input("請輸入書籍編號：").strip()
        if not book_id:
            print("書籍編號不可為空，請重新輸入。")
            continue
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM books WHERE id = ?", (book_id,))
            if cursor.fetchone() is not None:
                print("書籍編號已存在，請重新輸入。")
                continue
        except sqlite3.Error as exc:
            print(f"檢查書籍編號時發生資料庫錯誤：{exc}")
            return
        break

    while True:
        title = input("請輸入書名：").strip()
        if not title:
            print("書名不可為空，請重新輸入。")
            continue
        break

    while True:
        author = input("請輸入作者：").strip()
        if not author:
            print("作者不可為空，請重新輸入。")
            continue
        break

    while True:
        price_str = input("請輸入價格：").strip()
        try:
            price = int(price_str)
        except ValueError:
            print("價格須為大於 0 的整數，請重新輸入。")
            continue

        if price <= 0:
            print("價格須為大於 0 的整數，請重新輸入。")
            continue
        break

    try:
        add_book(conn, book_id, title, author, price)
        print("新增成功。")
    except sqlite3.IntegrityError:
        print("新增書籍失敗：書籍編號已存在或資料不符合限制。")
    except sqlite3.Error as exc:
        print(f"新增書籍失敗：{exc}")


def handle_search_books(conn: sqlite3.Connection) -> None:
    """處理選項 3：依書名關鍵字查詢書籍。

    Args:
        conn: 資料庫連線物件。
    """
    while True:
        keyword = input("請輸入書名關鍵字：").strip()
        if not keyword:
            print("關鍵字不可為空，請重新輸入。")
            continue
        break

    try:
        rows = search_books_by_title(conn, keyword)
    except sqlite3.Error as exc:
        print(f"查詢書籍失敗：{exc}")
        return

    print("\n--- 查詢結果 ---")
    if not rows:
        print("查無符合的書籍。")
        return
    print_books_table(rows)


def handle_toggle_borrow(conn: sqlite3.Connection) -> None:
    """處理選項 4：變更借閱狀態。

    Args:
        conn: 資料庫連線物件。
    """
    book_id = input("請輸入書籍編號：").strip()
    try:
        result = toggle_borrow_status(conn, book_id)
    except sqlite3.Error as exc:
        print(f"變更借閱狀態失敗：{exc}")
        return

    if result is None:
        print("查無此書籍編號")
        return

    title, new_borrowed = result
    status_text = "已借出" if new_borrowed == 1 else "可借閱"
    print(f"「{title}」的狀態已變更為：{status_text}")


def handle_last_three_and_stats(conn: sqlite3.Connection) -> None:
    """處理選項 5：顯示最後 3 筆書籍與統計。

    Args:
        conn: 資料庫連線物件。
    """
    try:
        last_rows = get_last_three_books(conn)
        stats = get_book_statistics(conn)
    except sqlite3.Error as exc:
        print(f"查詢最後 3 筆書籍或統計失敗：{exc}")
        return

    print("\n--- 最後 3 筆書籍 ---")
    if not last_rows:
        print("目前沒有書籍資料")
    else:
        print_books_table(last_rows)

    print("\n--- 書籍統計 ---")
    total_count = stats["total_count"]
    print(f"書籍總數：{total_count}")
    if total_count == 0:
        print("目前沒有書籍資料")
        return

    print(f"可借閱：{stats['available_count']}")
    print(f"已借出：{stats['borrowed_count']}")
    print(f"價格合計：{stats['total_price']:,} 元")
    print(f"平均價格：{stats['average_price']:.2f} 元")


def handle_export_json(conn: sqlite3.Connection) -> None:
    """處理選項 6：匯出書籍資料至 output.json。

    Args:
        conn: 資料庫連線物件。
    """
    try:
        exported_count = export_books_to_json(conn, "output.json")
        print(f"已匯出 {exported_count} 筆書籍資料至 output.json。")
    except sqlite3.Error as exc:
        print(f"匯出失敗（資料庫查詢錯誤）：{exc}")
    except OSError as exc:
        print(f"匯出失敗（檔案寫入錯誤）：{exc}")


def print_menu() -> None:
    """顯示主選單。"""
    print("\n--- 簡易書籍管理系統 ---")
    print("1. 顯示全部書籍")
    print("2. 新增書籍")
    print("3. 查詢書籍")
    print("4. 變更借閱狀態")
    print("5. 顯示最後 3 筆書籍與統計")
    print("6. 匯出書籍資料")
    print("7. 離開系統")
    print("-" * 24)


def main() -> None:
    """程式主流程：初始化資料庫、視需要匯入初始資料並進入選單迴圈。"""
    conn: sqlite3.Connection | None = None
    try:
        conn = connect_db("books.db")
        book_count = count_books(conn)
        if book_count == 0:
            imported_count = import_initial_books(conn, "books.json")
            print(f"已匯入 {imported_count} 筆初始書籍資料。")
    except FileNotFoundError as exc:
        print(f"啟動失敗，找不到初始資料檔：{exc}")
        if conn is not None:
            conn.close()
        return
    except json.JSONDecodeError as exc:
        print(f"啟動失敗，JSON 格式錯誤：{exc}")
        if conn is not None:
            conn.close()
        return
    except ValueError as exc:
        print(f"啟動失敗，初始資料內容錯誤：{exc}")
        if conn is not None:
            conn.close()
        return
    except sqlite3.Error as exc:
        print(f"啟動失敗，資料庫初始化或匯入錯誤：{exc}")
        if conn is not None:
            conn.close()
        return

    try:
        while True:
            print_menu()
            choice = input("請選擇功能：").strip()

            if choice == "1":
                handle_show_all(conn)
            elif choice == "2":
                handle_add_book(conn)
            elif choice == "3":
                handle_search_books(conn)
            elif choice == "4":
                handle_toggle_borrow(conn)
            elif choice == "5":
                handle_last_three_and_stats(conn)
            elif choice == "6":
                handle_export_json(conn)
            elif choice == "7":
                print("系統已退出。")
                break
            else:
                print("選項錯誤，請重新選擇。")
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    main()
