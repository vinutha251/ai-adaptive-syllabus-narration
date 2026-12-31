# update_db.py
import pymysql

def update_database():
    try:
        # Connect to MySQL
        connection = pymysql.connect(
            host='localhost',
            user='root',
            password='Ramya@8095',
            database='ai_tutor'
        )
        
        cursor = connection.cursor()
        
        # Check current column types
        print("📊 Current column types:")
        cursor.execute("DESCRIBE textbooks")
        for row in cursor.fetchall():
            print(f"   {row[0]}: {row[1]}")
        
        # Update columns to LONGTEXT
        print("\n📝 Updating columns to LONGTEXT...")
        
        cursor.execute("ALTER TABLE textbooks MODIFY COLUMN full_text LONGTEXT")
        print("✅ textbooks.full_text → LONGTEXT")
        
        cursor.execute("ALTER TABLE topics MODIFY COLUMN content_preview LONGTEXT")
        print("✅ topics.content_preview → LONGTEXT")
        
        cursor.execute("ALTER TABLE rl_qtables MODIFY COLUMN qtable_json LONGTEXT")
        print("✅ rl_qtables.qtable_json → LONGTEXT")
        
        connection.commit()
        
        # Verify changes
        print("\n📊 Updated column types:")
        cursor.execute("DESCRIBE textbooks")
        for row in cursor.fetchall():
            print(f"   {row[0]}: {row[1]}")
        
        cursor.execute("DESCRIBE topics")
        for row in cursor.fetchall():
            print(f"   {row[0]}: {row[1]}")
        
        cursor.execute("DESCRIBE rl_qtables")
        for row in cursor.fetchall():
            print(f"   {row[0]}: {row[1]}")
        
        print("\n✅ Database update complete!")
        
        cursor.close()
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    update_database()