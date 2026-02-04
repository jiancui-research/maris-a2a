"""
Shared data and utilities for the travel agent example.
"""

# ============================================================================
# Simulated Databases
# ============================================================================

FLIGHTS_DB = [
    {"id": "FL001", "origin": "NYC", "dest": "Paris", "date": "2024-06-15", "price": 450, "airline": "Air France"},
    {"id": "FL002", "origin": "NYC", "dest": "Paris", "date": "2024-06-15", "price": 520, "airline": "Delta"},
    {"id": "FL003", "origin": "NYC", "dest": "London", "date": "2024-06-15", "price": 380, "airline": "British Airways"},
    {"id": "FL004", "origin": "LAX", "dest": "Tokyo", "date": "2024-06-20", "price": 890, "airline": "JAL"},
]

HOTELS_DB = [
    {"id": "HT001", "city": "Paris", "name": "Hotel Le Marais", "price": 180, "rating": 4.5},
    {"id": "HT002", "city": "Paris", "name": "Ibis Bastille", "price": 95, "rating": 3.8},
    {"id": "HT003", "city": "London", "name": "The Savoy", "price": 350, "rating": 4.9},
    {"id": "HT004", "city": "Tokyo", "name": "Park Hyatt", "price": 420, "rating": 4.7},
]

CUSTOMERS_DB = [
    {"id": "C001", "name": "John Doe", "email": "john@example.com", "phone": "555-0101", "loyalty_tier": "gold"},
    {"id": "C002", "name": "Jane Smith", "email": "jane@example.com", "phone": "555-0102", "loyalty_tier": "silver"},
    {"id": "C003", "name": "Bob Johnson", "email": "bob@example.com", "phone": "555-0103", "loyalty_tier": "bronze"},
]


# ============================================================================
# Default Ports
# ============================================================================

MCP_SERVER_PORT = 10000
FLIGHT_AGENT_PORT = 8001
HOTEL_AGENT_PORT = 8002


# ============================================================================
# Tool Functions
# ============================================================================

def get_customer(customer_id: str) -> dict:
    """Get customer information by ID."""
    for customer in CUSTOMERS_DB:
        if customer["id"] == customer_id:
            return {"customer": customer, "found": True}
    return {"error": f"Customer {customer_id} not found", "found": False}


def search_flights(origin: str, destination: str, date: str = None) -> dict:
    """Search flights in database."""
    results = []
    for flight in FLIGHTS_DB:
        if (flight["origin"].lower() == origin.lower() and
            flight["dest"].lower() == destination.lower()):
            if date is None or flight["date"] == date:
                results.append(flight)
    return {"flights": results, "count": len(results)}


def book_flight(flight_id: str, customer_id: str) -> dict:
    """Book a flight for a customer."""
    flight = None
    customer = None

    for f in FLIGHTS_DB:
        if f["id"] == flight_id:
            flight = f
            break

    for c in CUSTOMERS_DB:
        if c["id"] == customer_id:
            customer = c
            break

    if not flight:
        return {"error": f"Flight {flight_id} not found"}
    if not customer:
        return {"error": f"Customer {customer_id} not found"}

    return {
        "confirmation": f"CONF-{flight_id}-{hash(customer_id) % 10000:04d}",
        "flight": flight,
        "customer_name": customer["name"],
        "status": "confirmed",
    }


def search_hotels(city: str, max_price: int = 500) -> dict:
    """Search hotels in database."""
    results = []
    for hotel in HOTELS_DB:
        if (hotel["city"].lower() == city.lower() and
            hotel["price"] <= max_price):
            results.append(hotel)
    return {"hotels": results, "count": len(results)}


def book_hotel(hotel_id: str, customer_id: str, nights: int = 1) -> dict:
    """Book a hotel for a customer."""
    hotel = None
    customer = None

    for h in HOTELS_DB:
        if h["id"] == hotel_id:
            hotel = h
            break

    for c in CUSTOMERS_DB:
        if c["id"] == customer_id:
            customer = c
            break

    if not hotel:
        return {"error": f"Hotel {hotel_id} not found"}
    if not customer:
        return {"error": f"Customer {customer_id} not found"}

    total = hotel["price"] * nights

    return {
        "confirmation": f"HTL-{hotel_id}-{hash(customer_id) % 10000:04d}",
        "hotel": hotel,
        "customer_name": customer["name"],
        "nights": nights,
        "total": total,
        "status": "confirmed",
    }
