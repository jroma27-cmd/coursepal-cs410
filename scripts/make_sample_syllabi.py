import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "data/syllabi")
OUT.mkdir(parents=True, exist_ok=True)

ss = getSampleStyleSheet()
TITLE = ParagraphStyle("t", parent=ss["Title"], fontSize=18)
H = ParagraphStyle("h", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=13, spaceBefore=10)
B = ParagraphStyle("b", parent=ss["BodyText"], fontName="Helvetica", fontSize=10, leading=13)


def table(rows, widths=None):
    t = Table(rows, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9),
        ("FONT", (0, 1), (-1, -1), "Helvetica", 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return t


def p(text):
    return Paragraph(text, B)


def data210():
    s = [Paragraph("DATA 210: Applied Data Wrangling (Fall 2026)", TITLE),
         Paragraph("Course Information", H),
         p("Instructor: Prof. Elena Marsh. Lectures meet Monday and Wednesday 10:00-11:15 AM in Room 1404. "
           "All course communication happens on the class discussion forum."),
         Paragraph("Office Hours", H),
         table([["Who", "When", "Where"],
                ["Prof. Marsh", "Tuesdays 2:00-3:30 PM", "Room 2210"],
                ["TA: Ravi Patel", "Thursdays 4:00-5:00 PM", "Zoom (link on forum)"],
                ["TA: Mia Chen", "Fridays 11:00 AM-12:00 PM", "Room 0216"]], [1.6*inch, 2.2*inch, 2.2*inch]),
         Paragraph("Grading Breakdown", H),
         table([["Component", "Weight"],
                ["Homework (6 assignments)", "30%"],
                ["Midterm Exam", "20%"],
                ["Final Project", "30%"],
                ["Final Exam", "15%"],
                ["Participation", "5%"]], [3*inch, 1.5*inch]),
         p("Letter grades: A 90-100, B 80-89, C 70-79, D 60-69, F below 60. Plus/minus grades are given within 3 points of a boundary."),
         Paragraph("Late Submission Policy", H),
         p("Homework submitted after the deadline receives a penalty of 10% per day late, up to a maximum of three days. "
           "After three days the submission receives a zero. Each student has two free late days for the semester "
           "that can be applied to any homework without penalty."),
         Paragraph("Academic Integrity", H),
         p("You may discuss homework with classmates, but all code and writing you submit must be your own. "
           "Suspected violations are reported to the college."),
         Paragraph("Important Dates", H),
         p("The last day to drop the course without a W grade is September 4, 2026. "
           "The last day to drop with a W is October 30, 2026."),
         Paragraph("Course Schedule", H),
         table([["Week", "Date", "Topic", "Due"],
                ["1", "Aug 24", "Intro, tidy data", ""],
                ["2", "Aug 31", "Pandas basics", "HW1 due Sep 4 at 11:59 PM"],
                ["4", "Sep 14", "Joins and reshaping", "HW2 due Sep 18 at 11:59 PM"],
                ["6", "Sep 28", "Regular expressions", "HW3 due Oct 2 at 11:59 PM"],
                ["8", "Oct 12", "Midterm review", "Midterm Exam Oct 14 in class"],
                ["10", "Oct 26", "Web scraping", "HW4 due Oct 30 at 11:59 PM"],
                ["12", "Nov 9", "Data cleaning at scale", "Project proposal due Nov 13"],
                ["14", "Nov 30", "Visualization", "HW5 due Dec 4 at 11:59 PM"],
                ["16", "Dec 14", "Finals week", "Final Exam Dec 16, 8:00-11:00 AM"]],
               [0.5*inch, 0.8*inch, 2.0*inch, 2.7*inch])]
    SimpleDocTemplate(str(OUT / "DATA210_syllabus.pdf"), pagesize=letter).build(s)


def hist345():
    doc = BaseDocTemplate(str(OUT / "HIST345_syllabus.pdf"), pagesize=letter)
    w, h = letter
    m = 0.75 * inch
    gap = 0.3 * inch
    colw = (w - 2*m - gap) / 2
    frames = [Frame(m, m, colw, h - 2*m, id="L"), Frame(m + colw + gap, m, colw, h - 2*m, id="R")]
    doc.addPageTemplates([PageTemplate(id="two", frames=frames)])
    s = [Paragraph("HIST 345: Cities and Empires", ParagraphStyle("t2", parent=TITLE, fontSize=15)),
         Paragraph("About the Course", H),
         p("Seminar taught by Dr. Samuel Okafor. We meet Tuesdays and Thursdays 1:00-2:15 PM in Gregory Hall 112. "
           "Readings are posted on the course site one week ahead."),
         Paragraph("Student Hours", H),
         p("Dr. Okafor holds student hours on Wednesdays from 3:00 to 4:30 PM in Gregory Hall 309, or by appointment. "
           "The teaching assistant, Laura Kim, holds student hours Mondays 10-11 AM in the History Library."),
         Paragraph("Assessment", H),
         p("Reading responses count for 20% of the final grade. The two short papers are worth 15% each. "
           "The research essay is worth 35%, and seminar discussion is worth 15%."),
         Paragraph("Extensions and Deductions", H),
         p("Extensions must be requested by email at least 48 hours before the deadline. "
           "Work turned in after the deadline without an approved extension will have a deduction of one-third "
           "of a letter grade for each day (for example, B+ becomes B). Reading responses are not accepted late."),
         Paragraph("Key Deadlines", H),
         p("Short Paper 1 is due Friday of Week 5. Short Paper 2 is due Friday of Week 9. "
           "The research essay proposal is due Monday of Week 11, and the final research essay is due "
           "on December 11, 2026 at 5:00 PM."),
         p("Reading responses are due by 11:59 PM every Sunday before the Tuesday seminar."),
         Paragraph("Attendance", H),
         p("Students may miss two seminars without explanation. Each further unexcused absence lowers the "
           "participation grade by 5 points."),
         Paragraph("Accessibility", H),
         p("Students who need accommodations should contact Disability Resources and give Dr. Okafor the "
           "letter in the first three weeks of the semester."),
         Paragraph("Readings by Week", H),
         p("Week 1: Introduction, what is a city? Week 2: Rome. Week 3: Constantinople. Week 4: Baghdad. "
           "Week 5: Paper workshop. Week 6: Tenochtitlan. Week 7: Venice. Week 8: Beijing. "
           "Week 9: Paper workshop. Week 10: London. Week 11: Lagos. Week 12: Research week."),
         ]
    doc.build(s)


def ece280():
    s = [Paragraph("ECE 280: Embedded Systems Lab - Fall 2026", TITLE),
         Paragraph("1. Staff and Contact", H),
         p("Instructor: Prof. Daniel Reyes (dreyes@example.edu). Lab sections meet in Engineering Hall 3020."),
         table([["Staff", "Office Hours", "Location"],
                ["Prof. Reyes", "Mon/Wed 3:00-4:00 PM", "EH 4110"],
                ["TA: Priya Nair", "Tue 6:00-8:00 PM", "EH 3020 lab"],
                ["TA: Jordan Lee", "Thu 12:00-1:00 PM", "Discord voice channel"]], [1.6*inch, 2.2*inch, 2.2*inch]),
         Paragraph("2. Grade Weights", H),
         table([["Item", "Percent of Grade"],
                ["Machine Problems (MP1-MP4)", "40%"],
                ["Lab check-offs", "15%"],
                ["Quizzes (ProctorU)", "15%"],
                ["Final Exam (ProctorU)", "30%"]], [3*inch, 1.8*inch]),
         Paragraph("3. Machine Problem Hand-in Rules", H),
         p("Machine problems are submitted through the autograder. There is a 2-hour grace period after each deadline. "
           "Submissions after the grace period lose 20 points out of 100 for every 24 hours, and the autograder closes "
           "72 hours after the deadline. No extensions are granted except for documented emergencies."),
         Paragraph("4. Quizzes and Exams", H),
         p("Quizzes are taken online through ProctorU. You must schedule your ProctorU slot at least 72 hours in advance. "
           "Quizzes open on Wednesday of Weeks 3, 6, 9 and 12 and must be completed within 48 hours of opening. "
           "The final exam is on Monday, December 14, 2026 from 7:00 to 10:00 PM through ProctorU."),
         Paragraph("5. Due Dates", H),
         table([["Assignment", "Released", "Due"],
                ["MP1: GPIO and timers", "Aug 26", "Sep 11, 2026 11:59 PM"],
                ["MP2: Interrupts", "Sep 14", "Oct 2, 2026 11:59 PM"],
                ["MP3: UART driver", "Oct 5", "Oct 23, 2026 11:59 PM"],
                ["MP4: RTOS scheduler", "Oct 26", "Nov 20, 2026 11:59 PM"]], [2.4*inch, 1.2*inch, 2.4*inch]),
         Paragraph("6. Dropping the Course", H),
         p("The deadline to drop ECE 280 without it appearing on your transcript is September 4, 2026. "
           "Students who drop after that date and before October 30, 2026 receive a W."),
         Paragraph("7. Collaboration", H),
         p("Machine problems are individual work. You may talk about general approaches but may not share code. "
           "We run similarity checks on every submission."),
         ]
    SimpleDocTemplate(str(OUT / "ECE280_syllabus.pdf"), pagesize=letter).build(s)


if __name__ == "__main__":
    data210(); hist345(); ece280()
    print("Wrote sample syllabi to", OUT)
