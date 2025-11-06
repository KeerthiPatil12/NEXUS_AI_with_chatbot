import sys
sys.path.append('.')
from app import app, db, Card, List
from datetime import datetime, timedelta

with app.app_context():
    lst = List.query.first()
    if lst:
        c1 = Card(title='Project Report', list_id=lst.id, deadline=datetime.utcnow() + timedelta(days=2))
        c2 = Card(title='Team Meeting', list_id=lst.id, deadline=datetime.utcnow() + timedelta(days=5))
        db.session.add_all([c1, c2])
        db.session.commit()
        print('✅ Added sample deadlines.')
    else:
        print('⚠️ No list found — create one first.')
