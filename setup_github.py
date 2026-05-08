"""
Run this script once to create the GitHub repo and push all sample Java files.
Usage: python setup_github.py

Requires: pip install PyGitHub python-dotenv
"""
import os
from dotenv import load_dotenv
load_dotenv()

from github import Github, Auth, GithubException

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
REPO_NAME = "healer-demo-app"

JAVA_FILES = {
    "src/main/java/com/example/OrderService.java": '''package com.example;

import java.util.List;

public class OrderService {
    
    private final PaymentService paymentService;
    private final InventoryService inventoryService;
    
    public OrderService(PaymentService paymentService, InventoryService inventoryService) {
        this.paymentService = paymentService;
        this.inventoryService = inventoryService;
    }
    
    public OrderResult processOrder(Order order) {
        // Validate order
        if (order == null) {
            throw new IllegalArgumentException("Order cannot be null");
        }
        
        // Get customer details - can be null for guest checkouts
        Customer customer = order.getCustomer();
        
        // Apply loyalty discount if customer has membership
        double discount = customer.getLoyaltyDiscount();  // LINE 142: NPE if guest checkout (customer is null)
        double finalAmount = order.getTotalAmount() - discount;
        
        // Process payment
        PaymentResult payment = paymentService.charge(order.getPaymentMethod(), finalAmount);
        
        if (!payment.isSuccessful()) {
            throw new PaymentException("Payment failed: " + payment.getErrorMessage());
        }
        
        // Update inventory
        for (OrderItem item : order.getItems()) {
            inventoryService.decrementStock(item.getProductId(), item.getQuantity());
        }
        
        return new OrderResult(order.getId(), payment.getTransactionId(), finalAmount);
    }
    
    public List<Order> getOrderHistory(String customerId) {
        // TODO: implement
        return null;
    }
}
''',
    "src/main/java/com/example/OrderController.java": '''package com.example;

import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    
    private final OrderService orderService;
    
    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }
    
    @PostMapping
    public OrderResult createOrder(@RequestBody Order order) {
        return orderService.processOrder(order);  // LINE 67
    }
    
    @GetMapping("/{customerId}/history")
    public java.util.List<Order> getOrderHistory(@PathVariable String customerId) {
        return orderService.getOrderHistory(customerId);
    }
}
''',
    "src/main/java/com/example/Customer.java": '''package com.example;

public class Customer {
    private String id;
    private String email;
    private String membershipTier; // "GOLD", "SILVER", null for guest
    
    public Customer(String id, String email, String membershipTier) {
        this.id = id;
        this.email = email;
        this.membershipTier = membershipTier;
    }
    
    public double getLoyaltyDiscount() {
        if ("GOLD".equals(membershipTier)) return 0.15;
        if ("SILVER".equals(membershipTier)) return 0.08;
        return 0.0;
    }
    
    public String getId() { return id; }
    public String getEmail() { return email; }
    public String getMembershipTier() { return membershipTier; }
}
''',
    "src/main/java/com/example/Order.java": '''package com.example;

import java.util.List;

public class Order {
    private String id;
    private Customer customer; // null for guest checkouts
    private List<OrderItem> items;
    private String paymentMethod;
    private double totalAmount;
    
    public Order(String id, Customer customer, List<OrderItem> items, String paymentMethod, double totalAmount) {
        this.id = id;
        this.customer = customer;
        this.items = items;
        this.paymentMethod = paymentMethod;
        this.totalAmount = totalAmount;
    }
    
    public String getId() { return id; }
    public Customer getCustomer() { return customer; } // returns null for guest orders
    public List<OrderItem> getItems() { return items; }
    public String getPaymentMethod() { return paymentMethod; }
    public double getTotalAmount() { return totalAmount; }
}
'''
}

def main():
    if not GITHUB_TOKEN:
        print("ERROR: GITHUB_TOKEN not set in .env")
        return

    g = Github(auth=Auth.Token(GITHUB_TOKEN))
    user = g.get_user()
    print(f"Authenticated as: {user.login}")

    # Create or get repo
    try:
        repo = user.create_repo(
            REPO_NAME,
            description="Demo app for Project Healer — contains intentional bugs for the bug-fixer agent",
            private=False,
            auto_init=True
        )
        print(f"✓ Created repo: {repo.html_url}")
    except GithubException as e:
        if "already exists" in str(e):
            repo = g.get_repo(f"{user.login}/{REPO_NAME}")
            print(f"✓ Repo already exists: {repo.html_url}")
        else:
            raise

    # Push Java files
    for path, content in JAVA_FILES.items():
        try:
            # Check if file exists
            try:
                existing = repo.get_contents(path)
                repo.update_file(path, f"Update {path}", content, existing.sha)
                print(f"  ↻ Updated: {path}")
            except GithubException:
                repo.create_file(path, f"Add {path}", content)
                print(f"  + Created: {path}")
        except Exception as e:
            print(f"  ✗ Failed {path}: {e}")

    print(f"\n✅ Done! Repo: {repo.html_url}")
    print(f"   Bug fixer will read from: {repo.html_url}/blob/main/src/main/java/com/example/OrderService.java")

if __name__ == "__main__":
    main()
