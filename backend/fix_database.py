# fix_database.py
"""
Run this script ONCE to update your database schema
"""

import pymysql
from sqlalchemy import text
from database.db import engine

def fix_database():
    print("="*60)
    print("🔧 FIXING DATABASE SCHEMA")
    print("="*60)
    
    try:
        with engine.connect() as conn:
            # 1. Check textbooks table
            print("\n📊 Checking textbooks table...")
            result = conn.execute(text("DESCRIBE textbooks"))
            columns = result.fetchall()
            for col in columns:
                print(f"   {col[0]}: {col[1]}")
            
            # 2. Change full_text to LONGTEXT
            print("\n📝 Changing full_text to LONGTEXT...")
            conn.execute(text("ALTER TABLE textbooks MODIFY COLUMN full_text LONGTEXT"))
            conn.commit()
            print("✅ full_text changed to LONGTEXT!")
            
            # 3. Check topics table
            print("\n📊 Checking topics table...")
            result = conn.execute(text("DESCRIBE topics"))
            columns = result.fetchall()
            for col in columns:
                print(f"   {col[0]}: {col[1]}")
            
            # 4. Change content_preview to LONGTEXT
            print("\n📝 Changing content_preview to LONGTEXT...")
            conn.execute(text("ALTER TABLE topics MODIFY COLUMN content_preview LONGTEXT"))
            conn.commit()
            print("✅ content_preview changed to LONGTEXT!")
            
            # 5. Check rl_qtables table
            print("\n📊 Checking rl_qtables table...")
            result = conn.execute(text("DESCRIBE rl_qtables"))
            columns = result.fetchall()
            for col in columns:
                print(f"   {col[0]}: {col[1]}")
            
            # 6. Change qtable_json to LONGTEXT
            print("\n📝 Changing qtable_json to LONGTEXT...")
            conn.execute(text("ALTER TABLE rl_qtables MODIFY COLUMN qtable_json LONGTEXT"))
            conn.commit()
            print("✅ qtable_json changed to LONGTEXT!")
            
            print("\n" + "="*60)
            print("✅ DATABASE FIX COMPLETE!")
            print("="*60)
            
            # 7. Verify all changes
            print("\n📊 Verifying all changes...")
            print("\nTextbooks table:")
            result = conn.execute(text("DESCRIBE textbooks"))
            for col in result:
                print(f"   {col[0]}: {col[1]}")
            
            print("\nTopics table:")
            result = conn.execute(text("DESCRIBE topics"))
            for col in result:
                print(f"   {col[0]}: {col[1]}")
            
            print("\nRL Qtables table:")
            result = conn.execute(text("DESCRIBE rl_qtables"))
            for col in result:
                print(f"   {col[0]}: {col[1]}")
            
    except Exception as e:
        print(f"\n❌ Error: {e}")
        print("\nIf you see an error, try running this SQL manually:")
        print("\nUSE ai_tutor;")
        print("ALTER TABLE textbooks MODIFY COLUMN full_text LONGTEXT;")
        print("ALTER TABLE topics MODIFY COLUMN content_preview LONGTEXT;")
        print("ALTER TABLE rl_qtables MODIFY COLUMN qtable_json LONGTEXT;")

if __name__ == "__main__":
    fix_database()