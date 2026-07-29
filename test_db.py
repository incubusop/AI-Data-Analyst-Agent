import asyncio
from backend.database.connection import init_db

async def main():
    try:
        await init_db()
        print("Success")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
