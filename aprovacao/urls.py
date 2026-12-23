from django.urls import path

from . import views

app_name = "aprovacao"

urlpatterns = [
    path("", views.fila, name="fila"),
    path("<int:pk>/aprovar/", views.aprovar, name="aprovar"),
    path("<int:pk>/recusar/", views.recusar, name="recusar"),
]
