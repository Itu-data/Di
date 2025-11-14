# main.py
from app import create_app, db
from app.utils.seed_data import seed_initial_data

app = create_app()

with app.app_context():
    db.create_all()
    seed_initial_data()

if __name__ == '__main__':
    app.run(debug=True)