"""Tài khoản khởi tạo riêng cho môi trường demo."""


def accounts(hash_password):
    return [
        ("manager", hash_password("Manager123!"), "manager", None),
        ("staff", hash_password("Staff123!"), "staff", "STR-1006"),
    ]
