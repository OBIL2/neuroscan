# PythonAnywhere WSGI file for NeuroScan AI.
#
# Copy everything below into the WSGI file PythonAnywhere gives you
# (Web tab -> "WSGI configuration file" link), replacing what's there.
# Then change the 3 values marked CHANGE ME.

import os
import sys

USERNAME = "yourusername"                                  # CHANGE ME: your PythonAnywhere username
FRONTEND_URL = "https://your-site.netlify.app"             # CHANGE ME: your Netlify address (no slash at the end)
SECRET_KEY = "change-this-to-any-long-random-text-1234567"  # CHANGE ME: any long random text

project = f"/home/{USERNAME}/neuroscan/backend"
if project not in sys.path:
    sys.path.insert(0, project)

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
os.environ["DEBUG"] = "0"
os.environ["SECRET_KEY"] = SECRET_KEY
os.environ["ALLOWED_HOSTS"] = f"{USERNAME}.pythonanywhere.com"
os.environ["CORS_ALLOWED_ORIGINS"] = FRONTEND_URL

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()
