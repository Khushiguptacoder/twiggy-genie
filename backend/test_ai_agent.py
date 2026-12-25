import asyncio
from app.ai_agent import generate_response

TOKEN = "PASTE_YOUR_JWT_TOKEN_HERE"


async def main():

    print("Welcome to Twiggy Genie! 🍔")

    message = "Find vegetarian restaurants in Delhi."

    print("\nUser:", message)

    response = await generate_response(
        user_message=message,
        access_token=TOKEN
    )

    print("\nTwiggy Genie:", response)


asyncio.run(main())