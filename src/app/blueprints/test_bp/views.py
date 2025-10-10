from flask import render_template, flash, redirect, url_for
from app.views import BaseView
# from .models import Auto


class TestView(BaseView):
    def index(self):
        return render_template('test_bp/index.html')



