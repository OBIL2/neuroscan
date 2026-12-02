"""Create the admin account from ADMIN_USERNAME / ADMIN_PASSWORD if it doesn't exist.

Free hosting has no shell, so this runs on every start instead of createsuperuser.
"""
import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create an admin user from environment variables (if set)."

    def handle(self, *args, **options):
        username = os.environ.get("ADMIN_USERNAME")
        password = os.environ.get("ADMIN_PASSWORD")
        if not username or not password:
            self.stdout.write("ADMIN_USERNAME/ADMIN_PASSWORD not set, skipping.")
            return
        if User.objects.filter(username=username).exists():
            self.stdout.write(f"Admin '{username}' already exists.")
            return
        User.objects.create_superuser(username=username, password=password)
        self.stdout.write(f"Created admin '{username}'.")
