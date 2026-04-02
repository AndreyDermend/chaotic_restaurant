#!/usr/bin/env python3
"""
CHAOTIC RESTAURANT SIMULATOR
Where orders get bungled, food gets burned, cashiers can't count,
cooks quit mid-shift, and new staff wander in off the street.

Multiprocessing & Threading versions included.
"""

import multiprocessing as mp
import threading
import queue as thread_queue
import random
import time
from datetime import datetime
from queue import Empty


# =============================================================================
#  MENU & CONSTANTS
# =============================================================================

MENU = {
    "Burger":     {"prep": 3,  "price": 8.99},
    "Pizza":      {"prep": 2,  "price": 12.99},
    "Salad":      {"prep": 4,  "price": 7.49},
    "Pasta":      {"prep": 6,  "price": 11.99},
    "Noodle":     {"prep": 12, "price": 9.99},
    "Fried Fish": {"prep": 10, "price": 13.49},
    "Apple Pie":  {"prep": 1,  "price": 4.99},
    "French Fry": {"prep": 1,  "price": 3.49},
}

FOOD_NAMES = list(MENU.keys())

CUSTOMERS = [
    "Alice", "Bob", "Charlie", "Diana", "Eve", "Frank",
    "Grace", "Hank", "Ivy", "Jake", "Luna", "Max",
    "Nora", "Oscar", "Penny", "Quinn", "Rosa", "Sam",
]

COOK_INSULTS = [
    "My grandmother cooks faster than this!",
    "I've seen microwaves with more talent.",
    "Gordon Ramsay would weep.",
    "Is this a kitchen or a daycare?",
    "I didn't go to culinary school for THIS.",
]

QUIT_EXCUSES = [
    "I just got a better offer from Wendy's!",
    "My horoscope said to follow my dreams!",
    "I can't work under these conditions!",
    "My therapist said I should quit!",
    "Life's too short for this!",
]


def ts():
    """Timestamp helper."""
    return datetime.now().strftime("%H:%M:%S")


def generate_orders(min_extra=5, max_extra=8):
    """
    Generate an order list. All 8 food types appear at least once,
    plus some random extras. Each order is a dict with a customer name.
    """
    items = list(FOOD_NAMES)  # guaranteed all 8
    extras = random.randint(min_extra, max_extra)
    for _ in range(extras):
        items.append(random.choice(FOOD_NAMES))
    random.shuffle(items)

    orders = []
    used_customers = set()
    for item in items:
        available = [c for c in CUSTOMERS if c not in used_customers]
        if not available:
            used_customers.clear()
            available = list(CUSTOMERS)
        cust = random.choice(available)
        used_customers.add(cust)
        orders.append({"item": item, "customer": cust})
    return orders


# =============================================================================
#  PART 1 — MULTIPROCESSING VERSION (Day Shift)
# =============================================================================

class OrderTakerProcess(mp.Process):
    """
    Takes customer orders and writes them on tickets.
    Sometimes writes down the completely wrong item.
    """

    def __init__(self, name, orders, kitchen_queue, start_num=1):
        super().__init__()
        self.worker_name = name
        self.orders = orders
        self.kitchen_q = kitchen_queue
        self.start_num = start_num

    def run(self):
        for i, order in enumerate(self.orders):
            time.sleep(random.uniform(3, 5))
            num = self.start_num + i
            item = order["item"]
            cust = order["customer"]

            if random.random() < 0.25:
                wrong = random.choice([f for f in FOOD_NAMES if f != item])
                print(f"[{ts()}]  {self.worker_name}: Order #{num} - "
                      f"{cust} said '{item}' but I wrote '{wrong}' ... oops")
                item = wrong
            else:
                print(f"[{ts()}]  {self.worker_name}: Order #{num} - "
                      f"{item} for {cust}")

            self.kitchen_q.put({
                "order_num": num,
                "item": item,
                "customer": cust,
                "taker": self.worker_name,
            })

        print(f"[{ts()}]  {self.worker_name}: That's all my tickets!")


class CookProcess(mp.Process):
    """
    Cooks food. Burns things. Takes smoke breaks.
    Occasionally quits in dramatic fashion.
    """

    def __init__(self, name, kitchen_queue, register_queue):
        super().__init__()
        self.worker_name = name
        self.kitchen_q = kitchen_queue
        self.register_q = register_queue

    def run(self):
        orders_cooked = 0

        while True:
            try:
                msg = self.kitchen_q.get(timeout=2)
            except Empty:
                continue

            if msg is None:
                self.register_q.put(None)
                print(f"[{ts()}]  {self.worker_name}: Shift's over, heading out.")
                break

            item = msg["item"]
            cust = msg["customer"]
            order_num = msg["order_num"]
            prep_time = MENU[item]["prep"]

            # Smoke break (12% chance)
            if random.random() < 0.12:
                break_time = random.randint(5, 8)
                print(f"[{ts()}]  {self.worker_name}: Smoke break! "
                      f"Leaving order #{order_num} ({item}) on the counter. "
                      f"Someone else grab it!")
                self.kitchen_q.put(msg)
                time.sleep(break_time)
                print(f"[{ts()}]  {self.worker_name}: Back from smoke break.")
                continue

            print(f"[{ts()}]  {self.worker_name}: Cooking {item} for {cust} "
                  f"(order #{order_num}, {prep_time}s)...")
            time.sleep(prep_time)

            # Burn (15% chance)
            if random.random() < 0.15:
                print(f"[{ts()}]  {self.worker_name}: BURNED the {item}! "
                      f"Starting over... {random.choice(COOK_INSULTS)}")
                time.sleep(prep_time)

            orders_cooked += 1
            print(f"[{ts()}]  {self.worker_name}: {item} for {cust} is READY! "
                  f"(my #{orders_cooked})")

            self.register_q.put({
                "order_num": order_num,
                "item": item,
                "customer": cust,
                "cook": self.worker_name,
                "price": MENU[item]["price"],
            })

            # Rage quit (8% after 3+ orders)
            if orders_cooked >= 3 and random.random() < 0.08:
                print(f"[{ts()}]  {self.worker_name}: "
                      f"{random.choice(QUIT_EXCUSES)} I QUIT! "
                      f"({orders_cooked} orders cooked)")
                break


class CashierProcess(mp.Process):
    """
    Rings up completed orders. Miscounts pennies regularly.
    Prints a shift summary at the end.
    """

    def __init__(self, name, register_queue):
        super().__init__()
        self.worker_name = name
        self.register_q = register_queue

    def run(self):
        actual_total = 0.0
        charged_total = 0.0
        orders_handled = 0
        tips = 0.0

        while True:
            try:
                msg = self.register_q.get(timeout=2)
            except Empty:
                continue

            if msg is None:
                break

            item = msg["item"]
            cust = msg["customer"]
            price = msg["price"]
            order_num = msg["order_num"]
            actual_total += price
            orders_handled += 1

            # Miscount (30% chance)
            if random.random() < 0.30:
                error = round(random.uniform(-0.50, 0.50), 2)
                wrong_price = round(price + error, 2)
                charged_total += wrong_price
                direction = "overcharged" if error > 0 else "undercharged"
                print(f"[{ts()}]  {self.worker_name}: Order #{order_num} "
                      f"{item} for {cust} - ${wrong_price:.2f}... "
                      f"wait, should be ${price:.2f}. ({direction})")
            else:
                charged_total += price
                print(f"[{ts()}]  {self.worker_name}: Order #{order_num} "
                      f"{item} for {cust} - ${price:.2f}. Have a nice day!")

            # Random tip (20% chance)
            if random.random() < 0.20:
                tip = round(random.uniform(0.50, 5.00), 2)
                tips += tip
                print(f"[{ts()}]     {cust} left a ${tip:.2f} tip!")

        print(f"\n{'='*50}")
        print(f"  {self.worker_name}'s REGISTER REPORT")
        print(f"{'='*50}")
        print(f"  Orders rung up : {orders_handled}")
        print(f"  Actual total   : ${actual_total:.2f}")
        print(f"  Register says  : ${charged_total:.2f}")
        diff = abs(actual_total - charged_total)
        if diff > 0.01:
            print(f"  Discrepancy    : ${diff:.2f}  (uh oh)")
        else:
            print(f"  Discrepancy    : $0.00  (miracle)")
        print(f"  Tips collected  : ${tips:.2f}")
        print(f"{'='*50}\n")


def run_process_restaurant():
    """Controller for the multiprocessing restaurant."""
    print("\n" + "=" * 60)
    print("   CHAOTIC RESTAURANT - DAY SHIFT (Multiprocessing)")
    print("=" * 60)

    all_orders = generate_orders(min_extra=5, max_extra=8)
    total = len(all_orders)
    item_list = ", ".join(o["item"] for o in all_orders)
    print(f"\n[{ts()}] MANAGER: {total} orders on the books today.")
    print(f"[{ts()}] MANAGER: Menu ticket - {item_list}\n")

    kitchen_q = mp.Queue()
    register_q = mp.Queue()

    split = total // 2
    batch_1 = all_orders[:split]
    batch_2 = all_orders[split:]

    # Starting crew
    ot_debbie = OrderTakerProcess("Debbie", batch_1, kitchen_q, start_num=1)
    cook_mike = CookProcess("Chef Mike", kitchen_q, register_q)
    cook_bobby = CookProcess("Chef Bobby", kitchen_q, register_q)
    cashier_karen = CashierProcess("Karen", register_q)

    active_cooks = [cook_mike, cook_bobby]
    active_cashiers = [cashier_karen]
    all_order_takers = [ot_debbie]

    print(f"[{ts()}] MANAGER: Restaurant is OPEN!")
    print(f"[{ts()}] MANAGER: Starting crew - Debbie (orders), "
          f"Chef Mike & Chef Bobby (kitchen), Karen (register)\n")

    ot_debbie.start()
    cook_mike.start()
    cook_bobby.start()
    cashier_karen.start()

    # Steve clocks in late
    time.sleep(12)
    print(f"\n[{ts()}] MANAGER: Steve! You're late! Get on orders!")
    ot_steve = OrderTakerProcess("Steve", batch_2, kitchen_q,
                                 start_num=len(batch_1) + 1)
    ot_steve.start()
    all_order_takers.append(ot_steve)

    # Chef Gordon clocks in
    time.sleep(15)
    print(f"\n[{ts()}] MANAGER: Chef Gordon just walked in! Reinforcements!")
    cook_gordon = CookProcess("Chef Gordon", kitchen_q, register_q)
    cook_gordon.start()
    active_cooks.append(cook_gordon)

    # Dave hops on second register
    time.sleep(10)
    print(f"\n[{ts()}] MANAGER: Dave, hop on the second register!")
    cashier_dave = CashierProcess("Dave", register_q)
    cashier_dave.start()
    active_cashiers.append(cashier_dave)

    # Wait for order takers
    for ot in all_order_takers:
        ot.join()
    print(f"\n[{ts()}] MANAGER: All orders are placed! Kitchen, finish up!\n")

    # Shutdown kitchen (extra Nones in case some cooks quit early)
    for _ in range(len(active_cooks) + 3):
        kitchen_q.put(None)
    for c in active_cooks:
        c.join(timeout=120)

    # Shutdown cashiers
    time.sleep(2)
    for _ in range(len(active_cashiers) + 2):
        register_q.put(None)
    for c in active_cashiers:
        c.join(timeout=30)

    print(f"[{ts()}] MANAGER: Restaurant is CLOSED for the day shift!\n")
    print("=" * 60)


# =============================================================================
#  PART 2 — THREADING VERSION (Night Shift)
# =============================================================================

class OrderTakerThread(threading.Thread):
    """Thread version - night shift is sleepier, 30% wrong order rate."""

    def __init__(self, name, orders, kitchen_queue, start_num=1):
        super().__init__()
        self.worker_name = name
        self.orders = orders
        self.kitchen_q = kitchen_queue
        self.start_num = start_num

    def run(self):
        for i, order in enumerate(self.orders):
            time.sleep(random.uniform(3, 5))
            num = self.start_num + i
            item = order["item"]
            cust = order["customer"]

            if random.random() < 0.30:
                wrong = random.choice([f for f in FOOD_NAMES if f != item])
                print(f"[{ts()}]  {self.worker_name}: Order #{num} - "
                      f"{cust} wanted '{item}'... I wrote '{wrong}'. "
                      f"I need coffee.")
                item = wrong
            else:
                print(f"[{ts()}]  {self.worker_name}: Order #{num} - "
                      f"{item} for {cust}")

            self.kitchen_q.put({
                "order_num": num,
                "item": item,
                "customer": cust,
                "taker": self.worker_name,
            })

        print(f"[{ts()}]  {self.worker_name}: Done. Can I go home now?")


class CookThread(threading.Thread):
    """Thread version - night shift cooks are grumpier."""

    def __init__(self, name, kitchen_queue, register_queue):
        super().__init__()
        self.worker_name = name
        self.kitchen_q = kitchen_queue
        self.register_q = register_queue

    def run(self):
        orders_cooked = 0

        while True:
            try:
                msg = self.kitchen_q.get(timeout=2)
            except thread_queue.Empty:
                continue

            if msg is None:
                self.register_q.put(None)
                print(f"[{ts()}]  {self.worker_name}: Finally. Clocking out.")
                break

            item = msg["item"]
            cust = msg["customer"]
            order_num = msg["order_num"]
            prep_time = MENU[item]["prep"]

            if random.random() < 0.15:
                nap_time = random.randint(6, 10)
                print(f"[{ts()}]  {self.worker_name}: 'Smoke break'... "
                      f"Leaving order #{order_num} ({item}) for someone else.")
                self.kitchen_q.put(msg)
                time.sleep(nap_time)
                print(f"[{ts()}]  {self.worker_name}: *yawns* I'm back.")
                continue

            print(f"[{ts()}]  {self.worker_name}: Cooking {item} for {cust} "
                  f"(order #{order_num}, {prep_time}s)...")
            time.sleep(prep_time)

            if random.random() < 0.20:
                print(f"[{ts()}]  {self.worker_name}: Charcoal {item}. "
                      f"Remaking... {random.choice(COOK_INSULTS)}")
                time.sleep(prep_time)

            orders_cooked += 1
            print(f"[{ts()}]  {self.worker_name}: {item} for {cust} is UP! "
                  f"(my #{orders_cooked})")

            self.register_q.put({
                "order_num": order_num,
                "item": item,
                "customer": cust,
                "cook": self.worker_name,
                "price": MENU[item]["price"],
            })

            if orders_cooked >= 3 and random.random() < 0.10:
                print(f"[{ts()}]  {self.worker_name}: "
                      f"{random.choice(QUIT_EXCUSES)} Peace out!")
                break


class CashierThread(threading.Thread):
    """Thread version - even worse at math when tired."""

    def __init__(self, name, register_queue):
        super().__init__()
        self.worker_name = name
        self.register_q = register_queue

    def run(self):
        actual_total = 0.0
        charged_total = 0.0
        orders_handled = 0
        tips = 0.0

        while True:
            try:
                msg = self.register_q.get(timeout=2)
            except thread_queue.Empty:
                continue

            if msg is None:
                break

            item = msg["item"]
            cust = msg["customer"]
            price = msg["price"]
            order_num = msg["order_num"]
            actual_total += price
            orders_handled += 1

            if random.random() < 0.40:
                error = round(random.uniform(-1.00, 1.00), 2)
                wrong_price = max(0.01, round(price + error, 2))
                charged_total += wrong_price
                print(f"[{ts()}]  {self.worker_name}: Order #{order_num} "
                      f"{item} for {cust} - ${wrong_price:.2f}... "
                      f"ugh, should be ${price:.2f}.")
            else:
                charged_total += price
                print(f"[{ts()}]  {self.worker_name}: Order #{order_num} "
                      f"{item} for {cust} - ${price:.2f}.")

            if random.random() < 0.15:
                tip = round(random.uniform(0.25, 3.00), 2)
                tips += tip
                print(f"[{ts()}]     {cust} tipped ${tip:.2f}.")

        print(f"\n{'='*50}")
        print(f"  {self.worker_name}'s REGISTER REPORT (Night)")
        print(f"{'='*50}")
        print(f"  Orders rung up : {orders_handled}")
        print(f"  Actual total   : ${actual_total:.2f}")
        print(f"  Register says  : ${charged_total:.2f}")
        diff = abs(actual_total - charged_total)
        if diff > 0.01:
            print(f"  Discrepancy    : ${diff:.2f}  (manager will not be happy)")
        else:
            print(f"  Discrepancy    : $0.00  (how?)")
        print(f"  Tips collected  : ${tips:.2f}")
        print(f"{'='*50}\n")


def run_thread_restaurant():
    """Controller for the threading restaurant (night shift)."""
    print("\n" + "=" * 60)
    print("   CHAOTIC RESTAURANT - NIGHT SHIFT (Threading)")
    print("=" * 60)

    all_orders = generate_orders(min_extra=4, max_extra=7)
    total = len(all_orders)
    item_list = ", ".join(o["item"] for o in all_orders)
    print(f"\n[{ts()}] NIGHT MANAGER: {total} late-night orders incoming.")
    print(f"[{ts()}] NIGHT MANAGER: Ticket - {item_list}\n")

    kitchen_q = thread_queue.Queue()
    register_q = thread_queue.Queue()

    split = total // 2
    batch_1 = all_orders[:split]
    batch_2 = all_orders[split:]

    ot_jenny = OrderTakerThread("Jenny", batch_1, kitchen_q, start_num=1)
    cook_rico = CookThread("Chef Rico", kitchen_q, register_q)
    cook_yuki = CookThread("Chef Yuki", kitchen_q, register_q)
    cashier_pat = CashierThread("Pat", register_q)

    active_cooks = [cook_rico, cook_yuki]
    active_cashiers = [cashier_pat]
    all_order_takers = [ot_jenny]

    print(f"[{ts()}] NIGHT MANAGER: Night shift begins. "
          f"Jenny (orders), Chef Rico & Chef Yuki (kitchen), Pat (register).\n")

    ot_jenny.start()
    cook_rico.start()
    cook_yuki.start()
    cashier_pat.start()

    time.sleep(10)
    print(f"\n[{ts()}] NIGHT MANAGER: Tyler just showed up. "
          f"Says he 'felt like working.' Take these orders.")
    ot_tyler = OrderTakerThread("Tyler", batch_2, kitchen_q,
                                start_num=len(batch_1) + 1)
    ot_tyler.start()
    all_order_takers.append(ot_tyler)

    time.sleep(12)
    print(f"\n[{ts()}] NIGHT MANAGER: Chef Marta is here! Kitchen backup.")
    cook_marta = CookThread("Chef Marta", kitchen_q, register_q)
    cook_marta.start()
    active_cooks.append(cook_marta)

    for ot in all_order_takers:
        ot.join()
    print(f"\n[{ts()}] NIGHT MANAGER: All tickets are in. Finish cooking!\n")

    for _ in range(len(active_cooks) + 3):
        kitchen_q.put(None)
    for c in active_cooks:
        c.join(timeout=120)

    time.sleep(2)
    for _ in range(len(active_cashiers) + 2):
        register_q.put(None)
    for c in active_cashiers:
        c.join(timeout=30)

    print(f"[{ts()}] NIGHT MANAGER: Restaurant is CLOSED. Go home.\n")
    print("=" * 60)


# =============================================================================
#  MAIN
# =============================================================================

if __name__ == "__main__":
    print("\n" + "*" * 60)
    print("*   WELCOME TO THE CHAOTIC RESTAURANT SIMULATOR        *")
    print("*" * 60)

    run_process_restaurant()

    print("\n\n--- Shift change in progress... ---\n\n")
    time.sleep(3)

    run_thread_restaurant()

    print("\n" + "*" * 60)
    print("*  BOTH SHIFTS COMPLETE. SEE YOU TOMORROW.              *")
    print("*" * 60 + "\n")
