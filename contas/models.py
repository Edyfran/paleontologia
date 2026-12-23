from django.contrib.auth.models import AbstractUser


class Usuario(AbstractUser):
    """Usuário do portal. Existe desde o início para poder ganhar campos depois."""

    class Meta(AbstractUser.Meta):
        verbose_name = "usuário"
        verbose_name_plural = "usuários"
