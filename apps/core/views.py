from django.http import JsonResponse
from django.shortcuts import render


def home(request):
    return render(request, "core/home.html")


def health(request):
    return JsonResponse({"status": "ok", "service": "taskforge"})
from django.db import connection, DatabaseError
from django.http import JsonResponse

def readiness(request):
    try:
        with connection.cursor() as cursor: cursor.execute("SELECT 1");cursor.fetchone()
    except DatabaseError:
        return JsonResponse({"status":"unavailable"},status=503)
    return JsonResponse({"status":"ready"})
