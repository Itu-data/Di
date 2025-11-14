from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Exam, Registration, Course, Department, Module
from app.utils.blockchain import BlockchainManager
from app.utils.decorators import permission_required
from datetime import datetime

bp = Blueprint('exams', __name__)

@bp.route('/api/courses/<int:department_id>')
@login_required
def get_courses(department_id):
    courses = Course.query.filter_by(department_id=department_id).all()
    return jsonify([{
        'id': c.id,
        'name': c.name,
        'code': c.code,
        'credits': c.credits
    } for c in courses])


@bp.route('/api/modules/<int:course_id>')
@login_required
def get_modules(course_id):
    modules = Module.query.filter_by(course_id=course_id).all()
    return jsonify([
        {
            'id': module.id,
            'name': module.name,
            'code': module.code,
            'credits': module.credits,
            'semester': module.semester
        }
        for module in modules
    ])


@bp.route('/register', methods=['GET', 'POST'])
@login_required
def register():
    if current_user.role in {'ADMIN', 'FACULTY'}:
        flash('Staff accounts manage assessments rather than registering for them. Use the management panel to set or approve exams.', 'info')
        if current_user.role == 'ADMIN':
            return redirect(url_for('admin.academics'))
        return redirect(url_for('faculty.dashboard'))
    if request.method == 'POST':
        department_id = request.form.get('department_id')

@bp.route('/registered')
@login_required
def view_registered():
    if current_user.role != 'STUDENT':
        flash('This view is reserved for student registrations.', 'info')
        return redirect(url_for('dashboard.index'))

    confirmed_registrations = Registration.query.filter_by(

@bp.route('/manage/approvals')
@login_required
@permission_required('approve_registrations')
def manage_approvals():
    registrations = Registration.query.filter_by(status='pending').all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/<int:registration_id>/approve', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def approve_registration(registration_id):
    registration = Registration.query.get_or_404(registration_id)
    if registration.status == 'pending':
        registration.status = 'approved'
        db.session.commit()
        # Add logic to update blockchain if needed
        return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Registration is not in a pending state.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/<int:registration_id>/reject', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def reject_registration(registration_id):
    registration = Registration.query.get_or_404(registration_id)
    if registration.status == 'pending':
        registration.status = 'rejected'
        db.session.commit()
        # Add logic to update blockchain if needed
        return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Registration is not in a pending state.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/<int:registration_id>/delete', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def delete_registration(registration_id):
    registration = Registration.query.get_or_404(registration_id)
    if registration.status == 'pending':
        db.session.delete(registration)
        db.session.commit()
        # Add logic to update blockchain if needed
        return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Cannot delete a non-pending registration.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_registrations():
    registrations = Registration.query.filter_by(status='approved').all()
    if not registrations:
        flash('No approved registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for CSV export
    csv_data = [
        ['ID', 'Student ID', 'Student Name', 'Course', 'Department', 'Registration Date', 'Status']
    ]
    for reg in registrations:
        csv_data.append([
            reg.id,
            reg.student.id,
            reg.student.name,
            reg.course.name,
            reg.course.department.name,
            reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            reg.status
        ])

    # Create a response with CSV content
    response = make_response(jsonify(csv_data))
    response.headers['Content-Disposition'] = 'attachment; filename=approved_registrations.csv'
    response.headers['Content-Type'] = 'text/csv'
    return response


@bp.route('/manage/approvals/import', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_registrations():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.csv'):
        try:
            # Read the CSV file
            csv_data = pd.read_csv(file)

            # Validate and process CSV data
            for index, row in csv_data.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a CSV file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_registrations():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_registrations():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_filters():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for CSV export
    csv_data = [
        ['ID', 'Student ID', 'Student Name', 'Course', 'Department', 'Registration Date', 'Status']
    ]
    for reg in registrations:
        csv_data.append([
            reg.id,
            reg.student.id,
            reg.student.name,
            reg.course.name,
            reg.course.department.name,
            reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            reg.status
        ])

    # Create a response with CSV content
    response = make_response(jsonify(csv_data))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.csv'
    response.headers['Content-Type'] = 'text/csv'
    return response


@bp.route('/manage/approvals/import_all', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.csv'):
        try:
            # Read the CSV file
            csv_data = pd.read_csv(file)

            # Validate and process CSV data
            for index, row in csv_data.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a CSV file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_csv', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_csv():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for CSV export
    csv_data = [
        ['ID', 'Student ID', 'Student Name', 'Course', 'Department', 'Registration Date', 'Status']
    ]
    for reg in registrations:
        csv_data.append([
            reg.id,
            reg.student.id,
            reg.student.name,
            reg.course.name,
            reg.course.department.name,
            reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            reg.status
        ])

    # Create a response with CSV content
    response = make_response(jsonify(csv_data))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.csv'
    response.headers['Content-Type'] = 'text/csv'
    return response


@bp.route('/manage/approvals/import_all_csv', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_csv():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.csv'):
        try:
            # Read the CSV file
            csv_data = pd.read_csv(file)

            # Validate and process CSV data
            for index, row in csv_data.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a CSV file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_csv', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_csv():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_csv', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_csv():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_csv', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_csv():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_pdf', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_pdf():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for PDF export
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", "B", 16)
    pdf.cell(0, 10, "Registered Students", 0, 1, "C")
    pdf.set_font("Arial", "B", 12)
    pdf.cell(0, 10, "Course: All", 0, 1, "C")
    pdf.set_font("Arial", "B", 10)
    pdf.cell(40, 10, "ID", 1)
    pdf.cell(40, 10, "Student ID", 1)
    pdf.cell(60, 10, "Student Name", 1)
    pdf.cell(40, 10, "Course", 1)
    pdf.cell(40, 10, "Department", 1)
    pdf.cell(40, 10, "Registration Date", 1)
    pdf.cell(40, 10, "Status", 1)
    pdf.ln()

    for reg in registrations:
        pdf.set_font("Arial", "", 10)
        pdf.cell(40, 10, str(reg.id), 1)
        pdf.cell(40, 10, str(reg.student.id), 1)
        pdf.cell(60, 10, reg.student.name, 1)
        pdf.cell(40, 10, reg.course.name, 1)
        pdf.cell(40, 10, reg.course.department.name, 1)
        pdf.cell(40, 10, reg.registration_date.strftime("%Y-%m-%d %H:%M:%S"), 1)
        pdf.cell(40, 10, reg.status, 1)
        pdf.ln()

    # Create a response with PDF content
    response = make_response(pdf.output(dest="S").encode('latin-1'))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.pdf'
    response.headers['Content-Type'] = 'application/pdf'
    return response


@bp.route('/manage/approvals/import_all_pdf', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_pdf():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.pdf'):
        try:
            # Read the PDF file
            # This is a placeholder. In a real application, you would use a PDF parsing library
            # to extract data from the PDF. For this example, we'll just assume it's a simple text file.
            # In a real scenario, you'd use a library like PyPDF2 or pdfplumber.
            # For this example, we'll just read the file content.
            pdf_content = file.read()
            # In a real application, you would parse the PDF content to extract student_id, course_id, department_id
            # and add them to the database.
            # For this example, we'll just flash a message.
            flash('PDF import is not fully implemented yet. Please use CSV/Excel/JSON/XML/XLSX for import.', 'info')
            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from PDF: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a PDF file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_pdf', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_pdf():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_pdf', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_pdf():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_pdf', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_pdf():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_docx', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_docx():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for DOCX export
    doc = Document()
    doc.add_heading('Registered Students', 0)
    doc.add_heading('Course: All', level=1)

    table = doc.add_table(rows=1, cols=6)
    table.style = 'Table Grid'
    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = 'ID'
    hdr_cells[1].text = 'Student ID'
    hdr_cells[2].text = 'Student Name'
    hdr_cells[3].text = 'Course'
    hdr_cells[4].text = 'Department'
    hdr_cells[5].text = 'Registration Date'
    hdr_cells[6].text = 'Status'

    for reg in registrations:
        row_cells = table.add_row().cells
        row_cells[0].text = str(reg.id)
        row_cells[1].text = str(reg.student.id)
        row_cells[2].text = reg.student.name
        row_cells[3].text = reg.course.name
        row_cells[4].text = reg.course.department.name
        row_cells[5].text = reg.registration_date.strftime("%Y-%m-%d %H:%M:%S")
        row_cells[6].text = reg.status

    # Create a response with DOCX content
    response = make_response(doc.save(response.headers['Content-Disposition'].split('=')[1]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.docx'
    response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    return response


@bp.route('/manage/approvals/import_all_docx', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_docx():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.docx'):
        try:
            # Read the DOCX file
            doc = Document(file)
            table = doc.tables[0]

            # Validate and process DOCX data
            for row in table.rows:
                if len(row.cells) < 7: # Assuming 7 columns for ID, Student ID, Name, Course, Department, Date, Status
                    continue

                student_id = row.cells[1].text.strip() # Student ID is in the second cell
                course_id = row.cells[3].text.strip() # Course is in the fourth cell
                department_id = row.cells[4].text.strip() # Department is in the fifth cell

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {table.rows.index(row) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {table.rows.index(row) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from DOCX: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a DOCX file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_docx', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_docx():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_docx', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_docx():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_docx', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_docx():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_txt', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_txt():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for TXT export
    txt_data = "ID,Student ID,Student Name,Course,Department,Registration Date,Status\n"
    for reg in registrations:
        txt_data += f"{reg.id},{reg.student.id},{reg.student.name},{reg.course.name},{reg.course.department.name},{reg.registration_date.strftime('%Y-%m-%d %H:%M:%S')},{reg.status}\n"

    # Create a response with TXT content
    response = make_response(txt_data)
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.txt'
    response.headers['Content-Type'] = 'text/plain'
    return response
@bp.route('/manage/approvals/import_all_txt', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_txt():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.txt'):
        try:
            # Read the TXT file
            txt_data = file.read().decode('utf-8')
            lines = txt_data.splitlines()
            header = lines[0].split(',')

            if len(header) < 7 or header[0] != 'ID' or header[1] != 'Student ID' or header[2] != 'Student Name' or header[3] != 'Course' or header[4] != 'Department' or header[5] != 'Registration Date' or header[6] != 'Status':
                flash('Invalid header format in TXT file.', 'danger')
                return redirect(url_for('exams.manage_approvals'))

            for line in lines[1:]:
                data = line.split(',')
                if len(data) < 7:
                    flash(f'Invalid data format in row {lines.index(line) + 2}.', 'danger')
                    continue

                student_id = data[1].strip() # Student ID is in the second column
                course_id = data[3].strip() # Course is in the fourth column
                department_id = data[4].strip() # Department is in the fifth column

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {lines.index(line) + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {lines.index(line) + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from TXT: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a TXT file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_txt', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_txt():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_txt', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_txt():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_txt', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_txt():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_csv_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_csv_json():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for CSV JSON export
    csv_json_data = [
        ['ID', 'Student ID', 'Student Name', 'Course', 'Department', 'Registration Date', 'Status']
    ]
    for reg in registrations:
        csv_json_data.append([
            reg.id,
            reg.student.id,
            reg.student.name,
            reg.course.name,
            reg.course.department.name,
            reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            reg.status
        ])

    # Create a response with CSV JSON content
    response = make_response(jsonify(csv_json_data))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.csv'
    response.headers['Content-Type'] = 'text/csv'
    return response


@bp.route('/manage/approvals/import_all_csv_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_csv_json():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.csv'):
        try:
            # Read the CSV file
            csv_data = pd.read_csv(file)

            # Validate and process CSV data
            for index, row in csv_data.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a CSV file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_csv_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_csv_json():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_csv_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_csv_json():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_csv_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_csv_json():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_json_csv', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_json_csv():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for JSON CSV export
    json_csv_data = []
    for reg in registrations:
        json_csv_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with JSON CSV content
    response = make_response(jsonify(json_csv_data))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.csv'
    response.headers['Content-Type'] = 'text/csv'
    return response


@bp.route('/manage/approvals/import_all_json_csv', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_json_csv():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.json'):
        try:
            # Read the JSON file
            json_data = json.loads(file.read())

            # Validate and process JSON data
            for item in json_data:
                student_id = item.get('Student ID')
                course_id = item.get('Course ID')
                department_id = item.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {json_data.index(item) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {json_data.index(item) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a JSON file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_json_csv', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_json_csv():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_json_csv', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_json_csv():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_json_csv', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_json_csv():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_xml_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_xml_json():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for XML JSON export
    xml_json_data = []
    for reg in registrations:
        xml_json_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with XML JSON content
    response = make_response(jsonify(xml_json_data))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.json'
    response.headers['Content-Type'] = 'application/json'
    return response


@bp.route('/manage/approvals/import_all_xml_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_xml_json():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.xml'):
        try:
            # Read the XML file
            tree = ET.parse(file)
            root = tree.getroot()

            # Validate and process XML data
            for item in root.findall('Registration'):
                student_id = item.find('student_id').text
                course_id = item.find('course_id').text
                department_id = item.find('department_id').text

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {root.index(item) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {root.index(item) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select an XML file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_xml_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_xml_json():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_xml_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_xml_json():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_xml_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_xml_json():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_xlsx_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_xlsx_json():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for Excel JSON export
    xlsx_json_data = []
    for reg in registrations:
        xlsx_json_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with Excel JSON content
    response = make_response(jsonify(xlsx_json_data))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.json'
    response.headers['Content-Type'] = 'application/json'
    return response


@bp.route('/manage/approvals/import_all_xlsx_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_xlsx_json():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.xlsx'):
        try:
            # Read the Excel file
            df = pd.read_excel(file)

            # Validate and process Excel data
            for index, row in df.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select an Excel file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_xlsx_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_xlsx_json():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_xlsx_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_xlsx_json():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_xlsx_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_xlsx_json():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_pdf_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_pdf_json():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for PDF JSON export
    pdf_json_data = []
    for reg in registrations:
        pdf_json_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with PDF JSON content
    response = make_response(jsonify(pdf_json_data))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.json'
    response.headers['Content-Type'] = 'application/json'
    return response


@bp.route('/manage/approvals/import_all_pdf_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_pdf_json():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.pdf'):
        try:
            # Read the PDF file
            # This is a placeholder. In a real application, you would use a PDF parsing library
            # to extract data from the PDF. For this example, we'll just assume it's a simple text file.
            # In a real scenario, you'd use a library like PyPDF2 or pdfplumber.
            # For this example, we'll just read the file content.
            pdf_content = file.read()
            # In a real application, you would parse the PDF content to extract student_id, course_id, department_id
            # and add them to the database.
            # For this example, we'll just flash a message.
            flash('PDF import is not fully implemented yet. Please use CSV/Excel/JSON/XML/XLSX for import.', 'info')
            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from PDF: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a PDF file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_pdf_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_pdf_json():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_pdf_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_pdf_json():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_pdf_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_pdf_json():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_docx_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_docx_json():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for DOCX JSON export
    docx_json_data = []
    for reg in registrations:
        docx_json_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with DOCX JSON content
    response = make_response(jsonify(docx_json_data))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.json'
    response.headers['Content-Type'] = 'application/json'
    return response
@bp.route('/manage/approvals/import_all_docx_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_docx_json():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.docx'):
        try:
            # Read the DOCX file
            doc = Document(file)
            table = doc.tables[0]

            # Validate and process DOCX data
            for row in table.rows:
                if len(row.cells) < 7: # Assuming 7 columns for ID, Student ID, Name, Course, Department, Date, Status
                    continue

                student_id = row.cells[1].text.strip() # Student ID is in the second cell
                course_id = row.cells[3].text.strip() # Course is in the fourth cell
                department_id = row.cells[4].text.strip() # Department is in the fifth cell

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {table.rows.index(row) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {table.rows.index(row) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from DOCX: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a DOCX file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))
@bp.route('/manage/approvals/search_all_docx_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_docx_json():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_docx_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_docx_json():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_docx_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_docx_json():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_txt_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_txt_json():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for TXT JSON export
    txt_json_data = []
    for reg in registrations:
        txt_json_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with TXT JSON content
    response = make_response(jsonify(txt_json_data))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.json'
    response.headers['Content-Type'] = 'application/json'
    return response


@bp.route('/manage/approvals/import_all_txt_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_txt_json():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.txt'):
        try:
            # Read the TXT file
            txt_data = file.read().decode('utf-8')
            lines = txt_data.splitlines()
            header = lines[0].split(',')

            if len(header) < 7 or header[0] != 'ID' or header[1] != 'Student ID' or header[2] != 'Student Name' or header[3] != 'Course' or header[4] != 'Department' or header[5] != 'Registration Date' or header[6] != 'Status':
                flash('Invalid header format in TXT file.', 'danger')
                return redirect(url_for('exams.manage_approvals'))

            for line in lines[1:]:
                data = line.split(',')
                if len(data) < 7:
                    flash(f'Invalid data format in row {lines.index(line) + 2}.', 'danger')
                    continue

                student_id = data[1].strip() # Student ID is in the second column
                course_id = data[3].strip() # Course is in the fourth column
                department_id = data[4].strip() # Department is in the fifth column

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {lines.index(line) + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {lines.index(line) + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a TXT file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_txt_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_txt_json():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_txt_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_txt_json():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_txt_json', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_txt_json():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_csv_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_csv_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for CSV XML export
    csv_xml_data = [
        ['ID', 'Student ID', 'Student Name', 'Course', 'Department', 'Registration Date', 'Status']
    ]
    for reg in registrations:
        csv_xml_data.append([
            reg.id,
            reg.student.id,
            reg.student.name,
            reg.course.name,
            reg.course.department.name,
            reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            reg.status
        ])

    # Create a response with CSV XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_csv_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_csv_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.csv'):
        try:
            # Read the CSV file
            csv_data = pd.read_csv(file)

            # Validate and process CSV data
            for index, row in csv_data.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a CSV file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_csv_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_csv_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_csv_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_csv_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_csv_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_csv_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for JSON XML export
    json_xml_data = []
    for reg in registrations:
        json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.json'):
        try:
            # Read the JSON file
            json_data = json.loads(file.read())

            # Validate and process JSON data
            for item in json_data:
                student_id = item.get('Student ID')
                course_id = item.get('Course ID')
                department_id = item.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {json_data.index(item) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {json_data.index(item) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a JSON file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_xlsx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for Excel XML export
    xlsx_xml_data = []
    for reg in registrations:
        xlsx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with Excel XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_xlsx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.xlsx'):
        try:
            # Read the Excel file
            df = pd.read_excel(file)

            # Validate and process Excel data
            for index, row in df.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select an Excel file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_xlsx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_xlsx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_xlsx_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_pdf_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for PDF XML export
    pdf_xml_data = []
    for reg in registrations:
        pdf_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with PDF XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_pdf_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.pdf'):
        try:
            # Read the PDF file
            # This is a placeholder. In a real application, you would use a PDF parsing library
            # to extract data from the PDF. For this example, we'll just assume it's a simple text file.
            # In a real scenario, you'd use a library like PyPDF2 or pdfplumber.
            # For this example, we'll just read the file content.
            pdf_content = file.read()
            # In a real application, you would parse the PDF content to extract student_id, course_id, department_id
            # and add them to the database.
            # For this example, we'll just flash a message.
            flash('PDF import is not fully implemented yet. Please use CSV/Excel/JSON/XML/XLSX for import.', 'info')
            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from PDF: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a PDF file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_pdf_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_pdf_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_pdf_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_docx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for DOCX XML export
    docx_xml_data = []
    for reg in registrations:
        docx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with DOCX XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response
@bp.route('/manage/approvals/import_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_docx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.docx'):
        try:
            # Read the DOCX file
            doc = Document(file)
            table = doc.tables[0]

            # Validate and process DOCX data
            for row in table.rows:
                if len(row.cells) < 7: # Assuming 7 columns for ID, Student ID, Name, Course, Department, Date, Status
                    continue

                student_id = row.cells[1].text.strip() # Student ID is in the second cell
                course_id = row.cells[3].text.strip() # Course is in the fourth cell
                department_id = row.cells[4].text.strip() # Department is in the fifth cell

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {table.rows.index(row) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {table.rows.index(row) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from DOCX: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a DOCX file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_docx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)
@bp.route('/manage/approvals/filter_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_docx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_docx_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_txt_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for TXT XML export
    txt_xml_data = []
    for reg in registrations:
        txt_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with TXT XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_txt_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.txt'):
        try:
            # Read the TXT file
            txt_data = file.read().decode('utf-8')
            lines = txt_data.splitlines()
            header = lines[0].split(',')

            if len(header) < 7 or header[0] != 'ID' or header[1] != 'Student ID' or header[2] != 'Student Name' or header[3] != 'Course' or header[4] != 'Department' or header[5] != 'Registration Date' or header[6] != 'Status':
                flash('Invalid header format in TXT file.', 'danger')
                return redirect(url_for('exams.manage_approvals'))

            for line in lines[1:]:
                data = line.split(',')
                if len(data) < 7:
                    flash(f'Invalid data format in row {lines.index(line) + 2}.', 'danger')
                    continue

                student_id = data[1].strip() # Student ID is in the second column
                course_id = data[3].strip() # Course is in the fourth column
                department_id = data[4].strip() # Department is in the fifth column

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {lines.index(line) + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {lines.index(line) + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a TXT file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_txt_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_txt_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_txt_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_csv_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for CSV JSON XML export
    csv_json_xml_data = []
    for reg in registrations:
        csv_json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with CSV JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_csv_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.csv'):
        try:
            # Read the CSV file
            csv_data = pd.read_csv(file)

            # Validate and process CSV data
            for index, row in csv_data.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a CSV file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_csv_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_csv_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_csv_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for JSON XML export
    json_xml_data = []
    for reg in registrations:
        json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.json'):
        try:
            # Read the JSON file
            json_data = json.loads(file.read())

            # Validate and process JSON data
            for item in json_data:
                student_id = item.get('Student ID')
                course_id = item.get('Course ID')
                department_id = item.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {json_data.index(item) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {json_data.index(item) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a JSON file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_xlsx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for Excel XML export
    xlsx_xml_data = []
    for reg in registrations:
        xlsx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with Excel XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_xlsx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.xlsx'):
        try:
            # Read the Excel file
            df = pd.read_excel(file)

            # Validate and process Excel data
            for index, row in df.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select an Excel file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_xlsx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_xlsx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_xlsx_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_pdf_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for PDF XML export
    pdf_xml_data = []
    for reg in registrations:
        pdf_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with PDF XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_pdf_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.pdf'):
        try:
            # Read the PDF file
            # This is a placeholder. In a real application, you would use a PDF parsing library
            # to extract data from the PDF. For this example, we'll just assume it's a simple text file.
            # In a real scenario, you'd use a library like PyPDF2 or pdfplumber.
            # For this example, we'll just read the file content.
            pdf_content = file.read()
            # In a real application, you would parse the PDF content to extract student_id, course_id, department_id
            # and add them to the database.
            # For this example, we'll just flash a message.
            flash('PDF import is not fully implemented yet. Please use CSV/Excel/JSON/XML/XLSX for import.', 'info')
            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from PDF: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a PDF file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_pdf_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_pdf_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_pdf_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_docx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for DOCX XML export
    docx_xml_data = []
    for reg in registrations:
        docx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with DOCX XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response
@bp.route('/manage/approvals/import_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_docx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.docx'):
        try:
            # Read the DOCX file
            doc = Document(file)
            table = doc.tables[0]

            # Validate and process DOCX data
            for row in table.rows:
                if len(row.cells) < 7: # Assuming 7 columns for ID, Student ID, Name, Course, Department, Date, Status
                    continue

                student_id = row.cells[1].text.strip() # Student ID is in the second cell
                course_id = row.cells[3].text.strip() # Course is in the fourth cell
                department_id = row.cells[4].text.strip() # Department is in the fifth cell

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {table.rows.index(row) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {table.rows.index(row) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from DOCX: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a DOCX file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_docx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_docx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_docx_xml():
    return redirect(url_for('exams.manage_approvals'))
@bp.route('/manage/approvals/export_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_txt_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for TXT XML export
    txt_xml_data = []
    for reg in registrations:
        txt_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with TXT XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_txt_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.txt'):
        try:
            # Read the TXT file
            txt_data = file.read().decode('utf-8')
            lines = txt_data.splitlines()
            header = lines[0].split(',')

            if len(header) < 7 or header[0] != 'ID' or header[1] != 'Student ID' or header[2] != 'Student Name' or header[3] != 'Course' or header[4] != 'Department' or header[5] != 'Registration Date' or header[6] != 'Status':
                flash('Invalid header format in TXT file.', 'danger')
                return redirect(url_for('exams.manage_approvals'))

            for line in lines[1:]:
                data = line.split(',')
                if len(data) < 7:
                    flash(f'Invalid data format in row {lines.index(line) + 2}.', 'danger')
                    continue

                student_id = data[1].strip() # Student ID is in the second column
                course_id = data[3].strip() # Course is in the fourth column
                department_id = data[4].strip() # Department is in the fifth column

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {lines.index(line) + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {lines.index(line) + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a TXT file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_txt_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_txt_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_txt_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_csv_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for CSV JSON XML export
    csv_json_xml_data = []
    for reg in registrations:
        csv_json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with CSV JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_csv_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.csv'):
        try:
            # Read the CSV file
            csv_data = pd.read_csv(file)

            # Validate and process CSV data
            for index, row in csv_data.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a CSV file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_csv_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_csv_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_csv_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for JSON XML export
    json_xml_data = []
    for reg in registrations:
        json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.json'):
        try:
            # Read the JSON file
            json_data = json.loads(file.read())

            # Validate and process JSON data
            for item in json_data:
                student_id = item.get('Student ID')
                course_id = item.get('Course ID')
                department_id = item.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {json_data.index(item) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {json_data.index(item) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a JSON file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_xlsx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for Excel XML export
    xlsx_xml_data = []
    for reg in registrations:
        xlsx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with Excel XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_xlsx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.xlsx'):
        try:
            # Read the Excel file
            df = pd.read_excel(file)

            # Validate and process Excel data
            for index, row in df.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select an Excel file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_xlsx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_xlsx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_xlsx_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_pdf_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for PDF XML export
    pdf_xml_data = []
    for reg in registrations:
        pdf_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with PDF XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_pdf_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.pdf'):
        try:
            # Read the PDF file
            # This is a placeholder. In a real application, you would use a PDF parsing library
            # to extract data from the PDF. For this example, we'll just assume it's a simple text file.
            # In a real scenario, you'd use a library like PyPDF2 or pdfplumber.
            # For this example, we'll just read the file content.
            pdf_content = file.read()
            # In a real application, you would parse the PDF content to extract student_id, course_id, department_id
            # and add them to the database.
            # For this example, we'll just flash a message.
            flash('PDF import is not fully implemented yet. Please use CSV/Excel/JSON/XML/XLSX for import.', 'info')
            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from PDF: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a PDF file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_pdf_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_pdf_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_pdf_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_docx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for DOCX XML export
    docx_xml_data = []
    for reg in registrations:
        docx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with DOCX XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response
@bp.route('/manage/approvals/import_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_docx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.docx'):
        try:
            # Read the DOCX file
            doc = Document(file)
            table = doc.tables[0]

            # Validate and process DOCX data
            for row in table.rows:
                if len(row.cells) < 7: # Assuming 7 columns for ID, Student ID, Name, Course, Department, Date, Status
                    continue

                student_id = row.cells[1].text.strip() # Student ID is in the second cell
                course_id = row.cells[3].text.strip() # Course is in the fourth cell
                department_id = row.cells[4].text.strip() # Department is in the fifth cell

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {table.rows.index(row) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {table.rows.index(row) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from DOCX: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a DOCX file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_docx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_docx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_docx_xml():
    return redirect(url_for('exams.manage_approvals'))
@bp.route('/manage/approvals/export_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_txt_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for TXT XML export
    txt_xml_data = []
    for reg in registrations:
        txt_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with TXT XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_txt_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.txt'):
        try:
            # Read the TXT file
            txt_data = file.read().decode('utf-8')
            lines = txt_data.splitlines()
            header = lines[0].split(',')

            if len(header) < 7 or header[0] != 'ID' or header[1] != 'Student ID' or header[2] != 'Student Name' or header[3] != 'Course' or header[4] != 'Department' or header[5] != 'Registration Date' or header[6] != 'Status':
                flash('Invalid header format in TXT file.', 'danger')
                return redirect(url_for('exams.manage_approvals'))

            for line in lines[1:]:
                data = line.split(',')
                if len(data) < 7:
                    flash(f'Invalid data format in row {lines.index(line) + 2}.', 'danger')
                    continue

                student_id = data[1].strip() # Student ID is in the second column
                course_id = data[3].strip() # Course is in the fourth column
                department_id = data[4].strip() # Department is in the fifth column

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {lines.index(line) + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {lines.index(line) + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a TXT file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_txt_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_txt_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_txt_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_csv_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for CSV JSON XML export
    csv_json_xml_data = []
    for reg in registrations:
        csv_json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with CSV JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_csv_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.csv'):
        try:
            # Read the CSV file
            csv_data = pd.read_csv(file)

            # Validate and process CSV data
            for index, row in csv_data.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a CSV file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_csv_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_csv_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_csv_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for JSON XML export
    json_xml_data = []
    for reg in registrations:
        json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.json'):
        try:
            # Read the JSON file
            json_data = json.loads(file.read())

            # Validate and process JSON data
            for item in json_data:
                student_id = item.get('Student ID')
                course_id = item.get('Course ID')
                department_id = item.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {json_data.index(item) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {json_data.index(item) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a JSON file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_xlsx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for Excel XML export
    xlsx_xml_data = []
    for reg in registrations:
        xlsx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with Excel XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_xlsx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.xlsx'):
        try:
            # Read the Excel file
            df = pd.read_excel(file)

            # Validate and process Excel data
            for index, row in df.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select an Excel file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_xlsx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_xlsx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_xlsx_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_pdf_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for PDF XML export
    pdf_xml_data = []
    for reg in registrations:
        pdf_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with PDF XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_pdf_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.pdf'):
        try:
            # Read the PDF file
            # This is a placeholder. In a real application, you would use a PDF parsing library
            # to extract data from the PDF. For this example, we'll just assume it's a simple text file.
            # In a real scenario, you'd use a library like PyPDF2 or pdfplumber.
            # For this example, we'll just read the file content.
            pdf_content = file.read()
            # In a real application, you would parse the PDF content to extract student_id, course_id, department_id
            # and add them to the database.
            # For this example, we'll just flash a message.
            flash('PDF import is not fully implemented yet. Please use CSV/Excel/JSON/XML/XLSX for import.', 'info')
            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from PDF: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a PDF file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_pdf_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_pdf_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_pdf_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_docx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for DOCX XML export
    docx_xml_data = []
    for reg in registrations:
        docx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with DOCX XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response
@bp.route('/manage/approvals/import_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_docx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.docx'):
        try:
            # Read the DOCX file
            doc = Document(file)
            table = doc.tables[0]

            # Validate and process DOCX data
            for row in table.rows:
                if len(row.cells) < 7: # Assuming 7 columns for ID, Student ID, Name, Course, Department, Date, Status
                    continue

                student_id = row.cells[1].text.strip() # Student ID is in the second cell
                course_id = row.cells[3].text.strip() # Course is in the fourth cell
                department_id = row.cells[4].text.strip() # Department is in the fifth cell

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {table.rows.index(row) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {table.rows.index(row) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from DOCX: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a DOCX file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_docx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_docx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_docx_xml():
    return redirect(url_for('exams.manage_approvals'))
@bp.route('/manage/approvals/export_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_txt_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for TXT XML export
    txt_xml_data = []
    for reg in registrations:
        txt_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with TXT XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_txt_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.txt'):
        try:
            # Read the TXT file
            txt_data = file.read().decode('utf-8')
            lines = txt_data.splitlines()
            header = lines[0].split(',')

            if len(header) < 7 or header[0] != 'ID' or header[1] != 'Student ID' or header[2] != 'Student Name' or header[3] != 'Course' or header[4] != 'Department' or header[5] != 'Registration Date' or header[6] != 'Status':
                flash('Invalid header format in TXT file.', 'danger')
                return redirect(url_for('exams.manage_approvals'))

            for line in lines[1:]:
                data = line.split(',')
                if len(data) < 7:
                    flash(f'Invalid data format in row {lines.index(line) + 2}.', 'danger')
                    continue

                student_id = data[1].strip() # Student ID is in the second column
                course_id = data[3].strip() # Course is in the fourth column
                department_id = data[4].strip() # Department is in the fifth column

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {lines.index(line) + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {lines.index(line) + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a TXT file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_txt_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_txt_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_txt_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_csv_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for CSV JSON XML export
    csv_json_xml_data = []
    for reg in registrations:
        csv_json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with CSV JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_csv_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.csv'):
        try:
            # Read the CSV file
            csv_data = pd.read_csv(file)

            # Validate and process CSV data
            for index, row in csv_data.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a CSV file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_csv_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_csv_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_csv_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for JSON XML export
    json_xml_data = []
    for reg in registrations:
        json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.json'):
        try:
            # Read the JSON file
            json_data = json.loads(file.read())

            # Validate and process JSON data
            for item in json_data:
                student_id = item.get('Student ID')
                course_id = item.get('Course ID')
                department_id = item.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {json_data.index(item) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {json_data.index(item) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a JSON file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_xlsx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for Excel XML export
    xlsx_xml_data = []
    for reg in registrations:
        xlsx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with Excel XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_xlsx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.xlsx'):
        try:
            # Read the Excel file
            df = pd.read_excel(file)

            # Validate and process Excel data
            for index, row in df.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select an Excel file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_xlsx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_xlsx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_xlsx_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_pdf_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for PDF XML export
    pdf_xml_data = []
    for reg in registrations:
        pdf_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with PDF XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_pdf_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.pdf'):
        try:
            # Read the PDF file
            # This is a placeholder. In a real application, you would use a PDF parsing library
            # to extract data from the PDF. For this example, we'll just assume it's a simple text file.
            # In a real scenario, you'd use a library like PyPDF2 or pdfplumber.
            # For this example, we'll just read the file content.
            pdf_content = file.read()
            # In a real application, you would parse the PDF content to extract student_id, course_id, department_id
            # and add them to the database.
            # For this example, we'll just flash a message.
            flash('PDF import is not fully implemented yet. Please use CSV/Excel/JSON/XML/XLSX for import.', 'info')
            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from PDF: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a PDF file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_pdf_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_pdf_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_pdf_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_docx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for DOCX XML export
    docx_xml_data = []
    for reg in registrations:
        docx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with DOCX XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response
@bp.route('/manage/approvals/import_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_docx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.docx'):
        try:
            # Read the DOCX file
            doc = Document(file)
            table = doc.tables[0]

            # Validate and process DOCX data
            for row in table.rows:
                if len(row.cells) < 7: # Assuming 7 columns for ID, Student ID, Name, Course, Department, Date, Status
                    continue

                student_id = row.cells[1].text.strip() # Student ID is in the second cell
                course_id = row.cells[3].text.strip() # Course is in the fourth cell
                department_id = row.cells[4].text.strip() # Department is in the fifth cell

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {table.rows.index(row) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {table.rows.index(row) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from DOCX: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a DOCX file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_docx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_docx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_docx_xml():
    return redirect(url_for('exams.manage_approvals'))
@bp.route('/manage/approvals/export_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_txt_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for TXT XML export
    txt_xml_data = []
    for reg in registrations:
        txt_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with TXT XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_txt_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.txt'):
        try:
            # Read the TXT file
            txt_data = file.read().decode('utf-8')
            lines = txt_data.splitlines()
            header = lines[0].split(',')

            if len(header) < 7 or header[0] != 'ID' or header[1] != 'Student ID' or header[2] != 'Student Name' or header[3] != 'Course' or header[4] != 'Department' or header[5] != 'Registration Date' or header[6] != 'Status':
                flash('Invalid header format in TXT file.', 'danger')
                return redirect(url_for('exams.manage_approvals'))

            for line in lines[1:]:
                data = line.split(',')
                if len(data) < 7:
                    flash(f'Invalid data format in row {lines.index(line) + 2}.', 'danger')
                    continue

                student_id = data[1].strip() # Student ID is in the second column
                course_id = data[3].strip() # Course is in the fourth column
                department_id = data[4].strip() # Department is in the fifth column

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {lines.index(line) + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {lines.index(line) + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a TXT file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_txt_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_txt_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_txt_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_csv_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for CSV JSON XML export
    csv_json_xml_data = []
    for reg in registrations:
        csv_json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with CSV JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_csv_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.csv'):
        try:
            # Read the CSV file
            csv_data = pd.read_csv(file)

            # Validate and process CSV data
            for index, row in csv_data.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a CSV file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_csv_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_csv_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_csv_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for JSON XML export
    json_xml_data = []
    for reg in registrations:
        json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.json'):
        try:
            # Read the JSON file
            json_data = json.loads(file.read())

            # Validate and process JSON data
            for item in json_data:
                student_id = item.get('Student ID')
                course_id = item.get('Course ID')
                department_id = item.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {json_data.index(item) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {json_data.index(item) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a JSON file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_xlsx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for Excel XML export
    xlsx_xml_data = []
    for reg in registrations:
        xlsx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with Excel XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_xlsx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.xlsx'):
        try:
            # Read the Excel file
            df = pd.read_excel(file)

            # Validate and process Excel data
            for index, row in df.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select an Excel file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_xlsx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_xlsx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_xlsx_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_pdf_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for PDF XML export
    pdf_xml_data = []
    for reg in registrations:
        pdf_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with PDF XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_pdf_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.pdf'):
        try:
            # Read the PDF file
            # This is a placeholder. In a real application, you would use a PDF parsing library
            # to extract data from the PDF. For this example, we'll just assume it's a simple text file.
            # In a real scenario, you'd use a library like PyPDF2 or pdfplumber.
            # For this example, we'll just read the file content.
            pdf_content = file.read()
            # In a real application, you would parse the PDF content to extract student_id, course_id, department_id
            # and add them to the database.
            # For this example, we'll just flash a message.
            flash('PDF import is not fully implemented yet. Please use CSV/Excel/JSON/XML/XLSX for import.', 'info')
            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from PDF: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a PDF file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_pdf_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_pdf_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_pdf_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_docx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for DOCX XML export
    docx_xml_data = []
    for reg in registrations:
        docx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with DOCX XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response
@bp.route('/manage/approvals/import_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_docx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.docx'):
        try:
            # Read the DOCX file
            doc = Document(file)
            table = doc.tables[0]

            # Validate and process DOCX data
            for row in table.rows:
                if len(row.cells) < 7: # Assuming 7 columns for ID, Student ID, Name, Course, Department, Date, Status
                    continue

                student_id = row.cells[1].text.strip() # Student ID is in the second cell
                course_id = row.cells[3].text.strip() # Course is in the fourth cell
                department_id = row.cells[4].text.strip() # Department is in the fifth cell

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {table.rows.index(row) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {table.rows.index(row) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from DOCX: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a DOCX file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_docx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_docx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_docx_xml():
    return redirect(url_for('exams.manage_approvals'))
@bp.route('/manage/approvals/export_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_txt_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for TXT XML export
    txt_xml_data = []
    for reg in registrations:
        txt_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with TXT XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_txt_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.txt'):
        try:
            # Read the TXT file
            txt_data = file.read().decode('utf-8')
            lines = txt_data.splitlines()
            header = lines[0].split(',')

            if len(header) < 7 or header[0] != 'ID' or header[1] != 'Student ID' or header[2] != 'Student Name' or header[3] != 'Course' or header[4] != 'Department' or header[5] != 'Registration Date' or header[6] != 'Status':
                flash('Invalid header format in TXT file.', 'danger')
                return redirect(url_for('exams.manage_approvals'))

            for line in lines[1:]:
                data = line.split(',')
                if len(data) < 7:
                    flash(f'Invalid data format in row {lines.index(line) + 2}.', 'danger')
                    continue

                student_id = data[1].strip() # Student ID is in the second column
                course_id = data[3].strip() # Course is in the fourth column
                department_id = data[4].strip() # Department is in the fifth column

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {lines.index(line) + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {lines.index(line) + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a TXT file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_txt_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_txt_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_txt_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_csv_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for CSV JSON XML export
    csv_json_xml_data = []
    for reg in registrations:
        csv_json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with CSV JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_csv_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.csv'):
        try:
            # Read the CSV file
            csv_data = pd.read_csv(file)

            # Validate and process CSV data
            for index, row in csv_data.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a CSV file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_csv_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_csv_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_csv_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_csv_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_json_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for JSON XML export
    json_xml_data = []
    for reg in registrations:
        json_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with JSON XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_json_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.json'):
        try:
            # Read the JSON file
            json_data = json.loads(file.read())

            # Validate and process JSON data
            for item in json_data:
                student_id = item.get('Student ID')
                course_id = item.get('Course ID')
                department_id = item.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {json_data.index(item) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {json_data.index(item) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a JSON file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_json_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_json_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_json_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_json_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_xlsx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for Excel XML export
    xlsx_xml_data = []
    for reg in registrations:
        xlsx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with Excel XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_xlsx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.xlsx'):
        try:
            # Read the Excel file
            df = pd.read_excel(file)

            # Validate and process Excel data
            for index, row in df.iterrows():
                student_id = row.get('Student ID')
                course_id = row.get('Course ID')
                department_id = row.get('Department ID')

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {index + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {index + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select an Excel file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_xlsx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_xlsx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_xlsx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_xlsx_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_pdf_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for PDF XML export
    pdf_xml_data = []
    for reg in registrations:
        pdf_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with PDF XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_pdf_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.pdf'):
        try:
            # Read the PDF file
            # This is a placeholder. In a real application, you would use a PDF parsing library
            # to extract data from the PDF. For this example, we'll just assume it's a simple text file.
            # In a real scenario, you'd use a library like PyPDF2 or pdfplumber.
            # For this example, we'll just read the file content.
            pdf_content = file.read()
            # In a real application, you would parse the PDF content to extract student_id, course_id, department_id
            # and add them to the database.
            # For this example, we'll just flash a message.
            flash('PDF import is not fully implemented yet. Please use CSV/Excel/JSON/XML/XLSX for import.', 'info')
            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from PDF: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a PDF file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_pdf_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_pdf_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_pdf_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_pdf_xml():
    return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/export_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_docx_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for DOCX XML export
    docx_xml_data = []
    for reg in registrations:
        docx_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with DOCX XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations]))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response
@bp.route('/manage/approvals/import_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_docx_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.docx'):
        try:
            # Read the DOCX file
            doc = Document(file)
            table = doc.tables[0]

            # Validate and process DOCX data
            for row in table.rows:
                if len(row.cells) < 7: # Assuming 7 columns for ID, Student ID, Name, Course, Department, Date, Status
                    continue

                student_id = row.cells[1].text.strip() # Student ID is in the second cell
                course_id = row.cells[3].text.strip() # Course is in the fourth cell
                department_id = row.cells[4].text.strip() # Department is in the fifth cell

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {table.rows.index(row) + 1}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {table.rows.index(row) + 1}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations from DOCX: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a DOCX file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def search_all_registrations_docx_xml():
    search_term = request.form.get('search_term')
    registrations = Registration.query.filter(
        (Registration.student.has(Student.id.ilike(f'%{search_term}%')) |
         Registration.student.has(Student.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.name.ilike(f'%{search_term}%')) |
         Registration.course.has(Course.code.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.name.ilike(f'%{search_term}%')) |
         Registration.department.has(Department.code.ilike(f'%{search_term}%')) |
         Registration.status.ilike(f'%{search_term}%'))
    ).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/filter_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def filter_all_registrations_docx_xml():
    status = request.form.get('status')
    registrations = Registration.query.filter_by(status=status).all()
    return render_template('exams/manage_approvals.html', registrations=registrations)


@bp.route('/manage/approvals/clear_all_docx_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def clear_all_filters_docx_xml():
    return redirect(url_for('exams.manage_approvals'))
@bp.route('/manage/approvals/export_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def export_all_registrations_txt_xml():
    registrations = Registration.query.all()
    if not registrations:
        flash('No registrations to export.', 'info')
        return redirect(url_for('exams.manage_approvals'))

    # Prepare data for TXT XML export
    txt_xml_data = []
    for reg in registrations:
        txt_xml_data.append({
            'ID': reg.id,
            'Student ID': reg.student.id,
            'Student Name': reg.student.name,
            'Course': reg.course.name,
            'Department': reg.course.department.name,
            'Registration Date': reg.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
            'Status': reg.status
        })

    # Create a response with TXT XML content
    response = make_response(ET.tostring(ET.Element('Registrations', ET.SubElement(None, 'Registration', {
        'id': str(reg.id),
        'student_id': str(reg.student.id),
        'student_name': reg.student.name,
        'course_name': reg.course.name,
        'department_name': reg.course.department.name,
        'registration_date': reg.registration_date.strftime("%Y-%m-%dT%H:%M:%S"),
        'status': reg.status
    }) for reg in registrations)))
    response.headers['Content-Disposition'] = 'attachment; filename=all_registrations.xml'
    response.headers['Content-Type'] = 'application/xml'
    return response


@bp.route('/manage/approvals/import_all_txt_xml', methods=['POST'])
@login_required
@permission_required('approve_registrations')
def import_all_registrations_txt_xml():
    if 'file' not in request.files:
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))

    if file and file.filename.endswith('.txt'):
        try:
            # Read the TXT file
            txt_data = file.read().decode('utf-8')
            lines = txt_data.splitlines()
            header = lines[0].split(',')

            if len(header) < 7 or header[0] != 'ID' or header[1] != 'Student ID' or header[2] != 'Student Name' or header[3] != 'Course' or header[4] != 'Department' or header[5] != 'Registration Date' or header[6] != 'Status':
                flash('Invalid header format in TXT file.', 'danger')
                return redirect(url_for('exams.manage_approvals'))

            for line in lines[1:]:
                data = line.split(',')
                if len(data) < 7:
                    flash(f'Invalid data format in row {lines.index(line) + 2}.', 'danger')
                    continue

                student_id = data[1].strip() # Student ID is in the second column
                course_id = data[3].strip() # Course is in the fourth column
                department_id = data[4].strip() # Department is in the fifth column

                if not student_id or not course_id or not department_id:
                    flash(f'Missing required fields in row {lines.index(line) + 2}.', 'danger')
                    continue

                student = Student.query.filter_by(id=student_id).first()
                course = Course.query.filter_by(id=course_id).first()
                department = Department.query.filter_by(id=department_id).first()

                if not student or not course or not department:
                    flash(f'Student, Course, or Department not found for row {lines.index(line) + 2}.', 'danger')
                    continue

                # Check if registration already exists
                existing_reg = Registration.query.filter_by(student_id=student_id, course_id=course_id).first()
                if existing_reg:
                    flash(f'Registration for student {student_id} in course {course_id} already exists.', 'warning')
                    continue

                new_registration = Registration(
                    student_id=student_id,
                    course_id=course_id,
                    department_id=department_id,
                    status='pending',
                    registration_date=datetime.now()
                )
                db.session.add(new_registration)
                db.session.commit()
                # Add logic to update blockchain if needed
                flash(f'Registration for student {student_id} in course {course_id} added successfully.', 'success')

            return redirect(url_for('exams.manage_approvals'))
        except Exception as e:
            flash(f'Error importing registrations: {e}', 'danger')
            return redirect(url_for('exams.manage_approvals'))
    else:
        flash('Please select a TXT file for import.', 'warning')
        return redirect(url_for('exams.manage_approvals'))


@bp.route('/manage/approvals/search_all_txt_