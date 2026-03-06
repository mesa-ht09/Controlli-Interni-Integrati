from passlib.hash import bcrypt
from db.connection import get_connection


def login(username: str, password: str) -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM users WHERE username = ? AND is_active = 1",
        (username,)
    ).fetchone()
    conn.close()

    if row is None:
        return None
    if not bcrypt.verify(password, row["password_hash"]):
        return None

    return {
        "id": row["id"],
        "username": row["username"],
        "email": row["email"],
        "role": row["role"],
        "legal_entity_id": row["legal_entity_id"],
    }


def require_roles(user: dict, allowed_roles: list[str]) -> bool:
    return user.get("role") in allowed_roles
