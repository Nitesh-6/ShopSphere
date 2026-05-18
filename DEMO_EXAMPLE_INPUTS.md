# ShopSphere Demo Example Inputs

Use these sample prompts while manually testing the Streamlit UI or `/chat` API.

## Basic mode (`basic`)

- Find running shoes under $120
- What are store hours in Bangalore?
- Apply coupon SUMMER20 to $200
- What is status of order SS-4821 for user [test@example.com](mailto:test@example.com)
- Show me available shoes under $100
- Can you recommend a budget electronics gift under $180?
- What are the store hours in Mumbai?
- Apply coupon WELCOME10 on a $150 cart

## Deep mode (`deep`)

- What are the top trending sneaker brands right now?
- Find me trending running shoes under $150 and apply coupon SUMMER20 to a $200 cart
- What are trending sports shoes this week under $100?
- What are the hottest sneaker drops this month?
- Recommend performance sneakers with the best customer ratings
- Show me trending workout shoes and their prices
- What are the latest athleisure trends for summer?

## Orchestrator mode (`orchestrator`)

- Check inventory for RUN-101 in Bangalore
- I want to return item RUN-101 from order SS-4821
- Track shipment TRK-99881
- Cancel order SS-4821 because I ordered by mistake
- Do I have any orders ready to ship?
- Verify stock for RUN-102 and tell me the nearest store
- What is the status of order SS-4822?
- Please help me return the wrong item from order SS-4823

## Auto mode (`auto`) - mixed realistic checks

- Need budget sneakers under $130
- Where is my order SS-4821?
- Check inventory for RUN-101 and also tell my order status
- What are trending running shoe brands right now and suggest options under $150
- Show me the best headphones under $200
- Apply coupon SPRING15 to my cart
- What are the store hours for Pune and can you suggest a gift?
- Track my shipment and check if the item is in stock

## Negative and edge tests

- Apply coupon INVALID123 on $250
- What is status of order 12345
- What is the status of order XYZ-9999?
- Check inventory for SKU ABC-000 in Delhi
- Apply coupon FIRST50 on a $20 cart
- What are store hours in Chennai?
- Empty input or blank prompt
- Ask a completely unrelated question like "Tell me a joke"

## Notes

- Use `auto` mode for natural demo flow.
- Use `deep` mode only when both `TAVILY_API_KEY` and `GOOGLE_API_KEY` are configured.
- Keep `session_id` fixed (for example, `demo-session`) to show live chat history continuity.

