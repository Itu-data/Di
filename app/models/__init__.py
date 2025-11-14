from app.models.user import User
from app.models.exam import Exam, Department, Course
from app.models.registration import Registration
from app.models.message import Message
from app.models.blockchain import BlockchainRecord
from app.models.module import Module
from app.models.token import APIToken

__all__ = ['User', 'Exam', 'Department', 'Course', 'Registration', 'Message', 'BlockchainRecord', 'Module', 'APIToken']
