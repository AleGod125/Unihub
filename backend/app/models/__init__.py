"""All tables. Import from here so every model is registered on the metadata."""
from .admissions import AdmissionApplication
from .academics import (
    Assessment,
    Attendance,
    ClassSession,
    CourseSection,
    Enrollment,
    Grade,
    GradeChange,
    ProgramCurriculum,
    SectionMeeting,
    Subject,
)
from .coursework import Activity, ActivityFile, Meeting, StoredFile, Submission, SubmissionFile
from .finance import Payment, StudentCharge, TuitionFee
from .institution import AcademicPeriod, Faculty, Program, University
from .messaging import AuditEvent, Conversation, ConversationMember, Message, Notification
from .people import ROLES, Professor, Profile, RoleAssignment, Student, User
from .ratings import ProfessorRating, RatingReceipt
from .records import StudentPeriodRecord
from .sessions import UserSession

__all__ = [
    "ROLES",
    "AdmissionApplication",
    "AcademicPeriod",
    "Activity",
    "ActivityFile",
    "Assessment",
    "Attendance",
    "AuditEvent",
    "ClassSession",
    "Conversation",
    "ConversationMember",
    "CourseSection",
    "Enrollment",
    "Faculty",
    "Grade",
    "GradeChange",
    "Meeting",
    "Message",
    "Notification",
    "Payment",
    "Professor",
    "ProfessorRating",
    "Profile",
    "Program",
    "ProgramCurriculum",
    "RatingReceipt",
    "RoleAssignment",
    "SectionMeeting",
    "Student",
    "StudentCharge",
    "StudentPeriodRecord",
    "StoredFile",
    "Subject",
    "Submission",
    "SubmissionFile",
    "TuitionFee",
    "University",
    "User",
    "UserSession",
]
