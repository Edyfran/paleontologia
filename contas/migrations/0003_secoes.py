from django.db import migrations

SECOES = {
    "artesaos": "Artesãos",
    "turismo": "Turismo",
    "dinotour": "Dinotour",
    "reflorestamento": "Reflorestamento",
    "educacao": "Educação",
    "biblioteca-3d": "Biblioteca 3D",
}


def criar(apps, schema_editor):
    Secao = apps.get_model("contas", "Secao")
    for slug, nome in SECOES.items():
        Secao.objects.using(schema_editor.connection.alias).get_or_create(
            slug=slug, defaults={"nome": nome}
        )


class Migration(migrations.Migration):
    dependencies = [("contas", "0002_secao_usuario_deve_trocar_senha_and_more")]

    operations = [migrations.RunPython(criar, migrations.RunPython.noop)]
