from sqlalchemy import text

from app.db.session import engine


try:
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT current_database(), current_user")
        )

        row = result.fetchone()

        print("Database connection successful!")
        print("Database:", row[0])
        print("User:", row[1])

except Exception as error:
    print("Database connection failed!")
    print(error)