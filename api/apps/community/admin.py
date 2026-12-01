from django.contrib import admin

from apps.community.models import Comment

# Developer tool only: moderation lives in the Next.js frontend
admin.site.register(Comment)
