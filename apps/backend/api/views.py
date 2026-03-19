from datetime import datetime
from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(["GET"])
def current_time(request):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return Response({"message": f"Hello from Django! The current time is {now}."})
