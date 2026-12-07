from django.contrib.auth.models import AbstractUser
from django.core.validators import MinLengthValidator, RegexValidator
from django.db import models
from django.db.models.functions import Lower

username_validator = RegexValidator(
    regex=r"^(?=.*[A-Za-z0-9])[A-Za-z0-9_.]+\Z",
    message="Kullanıcı adı yalnızca İngilizce harf, rakam, alt çizgi ve nokta içerebilir.",
)


class User(AbstractUser):
    username = models.CharField(
        "kullanıcı adı",
        max_length=30,
        unique=True,
        validators=[MinLengthValidator(3), username_validator],
        error_messages={"unique": "Bu kullanıcı adı alınmış."},
    )
    # Never shown on public pages or JSON responses.
    email = models.EmailField(
        "e-posta",
        unique=True,
        error_messages={"unique": "Bu e-posta adresi zaten kayıtlı."},
    )

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(
                Lower("username"),
                name="user_username_ci_unique",
                violation_error_message="Bu kullanıcı adı alınmış.",
            ),
            models.UniqueConstraint(
                Lower("email"),
                name="user_email_ci_unique",
                violation_error_message="Bu e-posta adresi zaten kayıtlı.",
            ),
        ]
