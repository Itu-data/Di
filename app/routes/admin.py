from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import User, Exam, Registration, Department, Course, Message, Module
from app.utils.blockchain import BlockchainManager
from app.utils.decorators import role_required, permission_required
from config import Config
from datetime import datetime
from sqlalchemy import or_
