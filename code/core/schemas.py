from ninja import Schema


class UserSchema(Schema):
    id: int
    username: str
    email: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    is_staff: bool = False


class UserCreateSchema(Schema):
    username: str
    password: str
    email: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    is_staff: bool = False


class UserUpdateSchema(Schema):
    username: str | None = None
    password: str | None = None
    email: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    is_staff: bool = False