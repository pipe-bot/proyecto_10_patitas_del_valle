from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('app_usuarios', '0002_limiteseguridad_verificacioncorreo_and_more'), ('auth', '0012_alter_user_first_name_max_length')]
    operations = [
        migrations.RunSQL(
            "CREATE UNIQUE INDEX patitas_correo_unico ON auth_user (LOWER(email)) WHERE email <> ''",
            "DROP INDEX patitas_correo_unico"),
        migrations.RunSQL(
            "CREATE UNIQUE INDEX patitas_usuario_unico ON auth_user (LOWER(username))",
            "DROP INDEX patitas_usuario_unico"),
    ]
