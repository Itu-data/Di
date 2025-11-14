# config.py
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / 'instance'
INSTANCE_DIR.mkdir(exist_ok=True)


class Config:
    """Central configuration shared across the system."""

    # Security
    SECRET_KEY = os.getenv('SECRET_KEY') or 'fumadesigns-dev-secret'
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL') or f"sqlite:///{INSTANCE_DIR / 'app.db'}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True}

    # Default Accounts (can be replaced via .env)
    ADMIN_EMAIL = os.getenv('ADMIN_EMAIL', 'it.admin@lesotho-university.ls')
    ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'Hlotse@2024')
    FACULTY_EMAIL = os.getenv('FACULTY_EMAIL', 'faculty.lead@lesotho-university.ls')
    FACULTY_PASSWORD = os.getenv('FACULTY_PASSWORD', 'Faculty@2024')

    # Role-based Access
    ROLES = {
        'STUDENT': {
            'name': 'Student',
            'permissions': [
                'view_own_data',
                'register_exams',
                'view_exams',
                'view_messages'
            ]
        },
        'FACULTY': {
            'name': 'Faculty',
            'permissions': [
                'view_own_data',
                'view_all_students',
                'manage_exams',
                'approve_registrations',
                'view_analytics',
                'send_messages',
                'review_tickets'
            ]
        },
        'ADMIN': {
            'name': 'Administrator',
            'permissions': [
                'view_all_data',
                'manage_users',
                'manage_exams',
                'approve_registrations',
                'view_analytics',
                'manage_security',
                'access_blockchain',
                'send_messages',
                'review_tickets'
            ]
        }
    }

    # Data Classification Levels
    DATA_CLASSIFICATION = {
        'Public': 'Details that can be shared in press releases or on notice boards.',
        'Internal': 'Operational schedules, module outlines, and campus memos.',
        'Confidential': 'Student records, registrations, grades, and ID numbers.',
        'Restricted': 'Credential secrets, blockchain hashes, and audit evidence.'
    }

    # Departments
    DEPARTMENTS = [
        'Information & Communication Technology',
        'Engineering & Mining',
        'Business & Entrepreneurship',
        'Health Sciences',
        'Tourism & Hospitality'
    ]

    # Courses per Department
    COURSES = {
        'Information & Communication Technology': [
            'Cloud Platforms in Lesotho',
            'Cybersecurity for Highlands',
            'Discrete Mathematics II',
            'Advanced Web Development'
        ],
        'Engineering & Mining': [
            'Sustainable Hydropower Systems',
            'Underground Mapping & Safety'
        ],
        'Business & Entrepreneurship': [
            'Highlands Venture Lab',
            'Cross-Border Trade Strategy'
        ],
        'Health Sciences': [
            'Community Wellness Informatics',
            'Telemedicine for Rural Clinics'
        ],
        'Tourism & Hospitality': [
            'Mountain Tourism Logistics',
            'Hospitality Design for Eco-Lodges'
        ]
    }

    # Basotho emergency or contact list
    BASOTHO_CONTACTS = [
        {'name': 'Thabo Mokoena', 'phone': '+266 5801 2233', 'location': 'Maseru'},
        {'name': 'Boitumelo Nthunya', 'phone': '+266 5855 9040', 'location': 'Leribe'},
        {'name': 'Khotso Sehlabaka', 'phone': '+266 5910 4411', 'location': 'Mokhotlong'},
        {'name': 'Lerato Mohapi', 'phone': '+266 5730 8872', 'location': "Qacha's Nek"},
        {'name': 'Palesa Motlatsi', 'phone': '+266 5899 5550', 'location': 'Mafeteng'},
    ]

    # Venues
    DEFAULT_VENUES = [
        'Maseru Innovation Hub',
        'Leribe Learning Centre',
        'Botha-Bothe Knowledge Lab',
        'Quthing Smart Campus',
        'Mokhotlong Digital Studio'
    ]

    # Additional settings
    ANALYTICS_COLORS = ['#4f46e5', '#22d3ee', '#f97316', '#10b981', '#ec4899', '#6366f1']
    SEARCH_RESULT_LIMIT = 25
    TWO_FACTOR_WINDOW = 1  # TOTP time window
