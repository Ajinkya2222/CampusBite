'''
Sample Data Initialization Script
Run this after first starting the application to populate with sample data
'''

from app import app, db
from models import User, Meal, Reservation, Store
from datetime import datetime, timedelta
import random

def init_sample_data():
    with app.app_context():
        print("Initializing sample data...")

        # Create sample students
        students = []
        departments = ['Computer Science', 'Engineering', 'Business', 'Arts', 'Science']

        for i in range(1, 11):
            username = f'student{i}'
            if not User.query.filter_by(username=username).first():
                student = User(
                    username=username,
                    email=f'student{i}@university.com',
                    role='student',
                    institution_id='23MIS0167' if i == 1 else f'DEMOSTU{i:04d}',
                    department=random.choice(departments)
                )
                student.set_password('password123')
                students.append(student)
                db.session.add(student)

        # Ensure the documented demo student identity exists even if a prior seed created it.
        demo_student = User.query.filter_by(username='student1').first()
        if demo_student and not demo_student.institution_id:
            demo_student.institution_id = '23MIS0167'

        # A clearly labelled demo employee uses the same ordering portal.
        if not User.query.filter_by(username='employee1').first():
            employee = User(username='employee1', email='employee1@university.demo', role='employee',
                            institution_id='EMP0001', department='Administration')
            employee.set_password('password123')
            db.session.add(employee)
        db.session.commit()
        print(f"✓ Created {len(students)} sample students and ensured employee1 demo account")

        # Create sample meals
        sample_meals = [
            {'name': 'Paneer Spring Rolls', 'description': 'Crispy rolls filled with spiced paneer and vegetables.', 'price': 110.00, 'category': 'snack', 'stock': 32, 'image_url': 'https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=900&q=85'},
            {'name': 'Veg Steamed Momos', 'description': 'Soft vegetable momos served with a tangy chilli dip.', 'price': 80.00, 'category': 'snack', 'stock': 42, 'image_url': 'https://images.unsplash.com/photo-1563245372-f21724e3856d?auto=format&fit=crop&w=900&q=85'},
            {'name': 'Iced Hazelnut Latte', 'description': 'Chilled espresso, milk and a hint of hazelnut.', 'price': 95.00, 'category': 'beverage', 'stock': 45, 'image_url': 'https://images.unsplash.com/photo-1461023058943-07fcbe16d735?auto=format&fit=crop&w=900&q=85'},
            {'name': 'Kadhai Paneer & Butter Roti', 'description': 'Paneer tossed in a rich, aromatic kadhai masala with soft rotis.', 'price': 145.00, 'category': 'lunch', 'stock': 28, 'image_url': 'https://images.unsplash.com/photo-1631452180519-c014fe946bc7?auto=format&fit=crop&w=900&q=85'},
            {'name': 'Aloo Gobi Rice Bowl', 'description': 'Homestyle potato and cauliflower masala served with steamed rice.', 'price': 105.00, 'category': 'lunch', 'stock': 34, 'image_url': 'https://images.unsplash.com/photo-1512058564366-18510be2db19?auto=format&fit=crop&w=900&q=85'},
            {'name': 'Chicken Biryani', 'description': 'Fragrant basmati rice layered with spiced chicken and herbs.', 'price': 160.00, 'category': 'lunch', 'stock': 25, 'image_url': 'https://images.unsplash.com/photo-1563379091339-03246963d96c?auto=format&fit=crop&w=900&q=85'},
            {'name': 'Masala Dosa', 'description': 'Golden crisp dosa with potato masala, sambar and chutneys.', 'price': 75.00, 'category': 'breakfast', 'stock': 30, 'image_url': 'https://images.unsplash.com/photo-1589301760014-d929f3979dbc?auto=format&fit=crop&w=900&q=85'},
            {'name': 'Idli Sambar', 'description': 'Fluffy steamed idlis with warm sambar and coconut chutney.', 'price': 55.00, 'category': 'breakfast', 'stock': 40, 'image_url': 'https://images.unsplash.com/photo-1589301760014-d929f3979dbc?auto=format&fit=crop&w=900&q=85'},
            {'name': 'Chilli Garlic Noodles', 'description': 'Wok-tossed noodles with vegetables, garlic and a little heat.', 'price': 115.00, 'category': 'lunch', 'stock': 30, 'image_url': 'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?auto=format&fit=crop&w=900&q=85'},
            {'name': 'Corn Cheese Sandwich', 'description': 'Toasted sandwich with sweet corn, cheese and herbs.', 'price': 70.00, 'category': 'snack', 'stock': 38, 'image_url': 'https://images.unsplash.com/photo-1528735602780-2552fd46c7af?auto=format&fit=crop&w=900&q=85'},
            {'name': 'Mango Lassi', 'description': 'Creamy yoghurt drink blended with mango.', 'price': 60.00, 'category': 'beverage', 'stock': 35, 'image_url': 'https://images.unsplash.com/photo-1570197788417-0e82375c9371?auto=format&fit=crop&w=900&q=85'},
            {'name': 'Chocolate Brownie', 'description': 'Soft, rich chocolate brownie for a sweet break.', 'price': 55.00, 'category': 'snack', 'stock': 40, 'image_url': 'https://images.unsplash.com/photo-1606313564200-e75d5e30476c?auto=format&fit=crop&w=900&q=85'},
            {'name': 'Filter Coffee', 'description': 'South Indian filter coffee with a smooth, bold finish.', 'price': 35.00, 'category': 'beverage', 'stock': 100, 'image_url': 'https://images.unsplash.com/photo-1509042239860-f550ce710b93?auto=format&fit=crop&w=900&q=85'},
        ]

        meals_created = 0
        for meal_data in sample_meals:
            if not Meal.query.filter_by(name=meal_data['name']).first():
                meal = Meal(**meal_data, is_available=True)
                db.session.add(meal)
                meals_created += 1

        db.session.commit()
        print(f"✓ Created {meals_created} sample meals")

        # Attach fresh sample meals to separate stalls so marketplace browsing works
        # immediately on the first seed run (without needing a server restart).
        store_by_slug = {store.slug: store for store in Store.query.all()}
        for meal in Meal.query.filter_by(store_id=None).all():
            value = f"{meal.name} {meal.category}".lower()
            if any(word in value for word in ('coffee', 'latte', 'lassi', 'juice', 'drink', 'beverage', 'brownie', 'cake')):
                target = store_by_slug.get('campus-brew-lab')
            elif any(word in value for word in ('dosa', 'idli', 'breakfast', 'tiffin')):
                target = store_by_slug.get('the-tiffin-table')
            elif any(word in value for word in ('salad', 'avocado', 'vegetable', 'veg', 'aloo gobi', 'corn cheese')):
                target = store_by_slug.get('green-fork-kitchen')
            else:
                target = store_by_slug.get('wok-and-roll')
            if target:
                meal.store_id = target.id
        db.session.commit()
        print("✓ Assigned sample meals to the campus food stalls")

        # Create sample historical reservations for ML training
        all_students = User.query.filter_by(role='student').all()
        all_meals = Meal.query.all()

        if all_students and all_meals and Reservation.query.count() == 0:
            reservations_created = 0
            # Create reservations for past 30 days
            for days_ago in range(30, 0, -1):
                # Create 5-15 reservations per day
                num_reservations = random.randint(5, 15)

                for _ in range(num_reservations):
                    student = random.choice(all_students)
                    meal = random.choice(all_meals)

                    # Random time between 8 AM and 7 PM
                    hour = random.randint(8, 19)
                    pickup_time = datetime.now() - timedelta(days=days_ago, hours=random.randint(0, 23))
                    pickup_time = pickup_time.replace(hour=hour, minute=random.choice([0, 15, 30, 45]))

                    # Create reservation
                    reservation = Reservation(
                        user_id=student.id,
                        meal_id=meal.id,
                        pickup_time=pickup_time,
                        quantity=random.randint(1, 2),
                        status='completed'
                    )
                    reservation.generate_token()
                    db.session.add(reservation)
                    reservations_created += 1

            db.session.commit()
            print(f"✓ Created {reservations_created} historical reservations for ML training")

        print("\n✓✓✓ Sample data initialization complete! ✓✓✓")
        print("\nYou can now:")
        print("1. Login as admin (username: admin, password: admin123)")
        print("2. Student demo: student1 / password123 (ID 23MIS0167)")
        print("3. Employee demo: employee1 / password123 (ID EMP0001)")
        print("4. Train the ML model from the Analytics page")
        print("\nRun the application: python app.py")

if __name__ == '__main__':
    init_sample_data()
