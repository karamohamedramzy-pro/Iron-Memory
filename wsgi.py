# -*- coding: utf-8 -*-
"""نقطة دخول WSGI لاستضافة PythonAnywhere (ولأي خادم WSGI آخر).
الخادم يستورد الكائن باسم application من هذا الملف."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app as application  # noqa: E402

__all__ = ["application"]
