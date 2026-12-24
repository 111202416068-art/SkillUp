from ninja import NinjaAPI, Schema
from .apiv4.auth import JWTAuth
from ninja.errors import HttpError
from pydantic import field_validator
import re
from .models import User, CourseMember, CourseContent,Comment,Course
from typing import List

apiv1 = NinjaAPI()

@apiv1.get('/hello')
def helloApi(request):
    return "Menyala abangkuh ..."

@apiv1.get('calc/{nil1}/{opr}/{nil2}')
def calculator(request, nil1:int, opr:str, nil2:int):
    if opr == '+':
        hasil = nil1 + nil2
    elif opr == '-':
        hasil = nil1 - nil2
    elif opr in ('x', '*'):
        hasil = nil1 * nil2
    elif opr in ('/', ':'):
        if nil2 == 0:
            raise HttpError(400, "Tidak bisa membagi dengan nol")
        hasil = nil1 / nil2
    else:
        raise HttpError(400, f"Operator tidak didukung: {opr}")

    return {'nilai1': nil1, 'nilai2': nil2, 'operator': opr, 'hasil': hasil}

@apiv1.post('hello/')
def helloPost(request):
    if 'nama' in request.POST:
        return f"Selamat menikmati ya {request.POST['nama']}"
    return "Selamat tinggal dan pergi lagi"

@apiv1.put('users/{id}')
def userUpdate(request, id:int):
    return f"User dengan id {id} Nama aslinya adalah Herdiono kemudian diganti menjadi {request.body}"

@apiv1.delete('users/{id}')
def userDelete(request, id:int):
    return f"Hapus user dengan id: {id}"

class Kalkulator(Schema):
    nil1: int
    nil2: int
    opr: str
    hasil: int = 0

    def calcHasil(self):
        if self.opr == '+':
            hasil = self.nil1 + self.nil2
        elif self.opr == '-':
            hasil = self.nil1 - self.nil2
        elif self.opr in ('x', '*'):
            hasil = self.nil1 * self.nil2
        elif self.opr in ('/', ':'):
            if self.nil2 == 0:
                raise HttpError(400, "Tidak bisa membagi dengan nol")
            hasil = self.nil1 / self.nil2
        else:
            raise HttpError(400, f"Operator tidak didukung: {self.opr}")

        return hasil

@apiv1.post('calc')
def postCalc(request, skim : Kalkulator):
    hasil = skim.calcHasil()
    return {
        'nilai1': skim.nil1,
        'nilai2': skim.nil2,
        'operator': skim.opr,
        'hasil': hasil,
    }

class Register(Schema):
    username: str
    password: str
    email: str
    first_name: str
    last_name: str

    @field_validator("username")
    @classmethod
    def validate_username(cls, value):
        if len(value) < 5:
            raise ValueError("Username minimal terdiri dari 5 karakter")
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):
        if len(value) < 8:
            raise ValueError("Password minimal terdiri dari 8 karakter")
        if not re.match(r"^(?=.*[A-Za-z])(?=.*\d).+$", value):
            raise ValueError("Password harus mengandung huruf dan angka")
        return value

class UserOut(Schema):
    id: int
    username: str
    first_name: str
    last_name: str
    email: str

@apiv1.post('register/', response=UserOut)
def register(request, data:Register):
    """Endpoint untuk registrasi pengguna dengan validasi inputan:
    - username: minimal terdiri dari 5 karakter
    - password: minimal terdiri dari 8 karakter dan harus mengandung huruf dan angka
    """
    if User.objects.filter(username=data.username).exists():
        raise HttpError(409, "Username sudah dipakai")
    newUser = User.objects.create_user(username=data.username,
                                password=data.password,
                                email=data.email,
                                first_name=data.first_name,
                                last_name=data.last_name)
    return newUser

class UserSchema(Schema):
    id: int
    username: str
    first_name: str
    last_name: str
    email: str

@apiv1.get("/users", response=List[UserSchema], auth=JWTAuth())
def list_users(request):
    """Daftar user (khusus admin; sebelumnya terbuka untuk publik dan membocorkan email)."""
    if not request.auth.is_staff:
        raise HttpError(403, "Hanya admin yang boleh melihat daftar user")
    users = User.objects.all()
    return users