from django.contrib import admin

from apps.notifications.models import Notification

# Developer tool only: users read notifications in the Next.js frontend
admin.site.register(Notification)
