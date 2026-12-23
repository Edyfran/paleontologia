from django.urls import path

from . import views

app_name = "paginas"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("en/", views.sem_traducao, {"idioma": "en"}, name="en"),
    path("es/", views.sem_traducao, {"idioma": "es"}, name="es"),
    path("saude/", views.saude, name="saude"),
]
