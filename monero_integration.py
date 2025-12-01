#!/usr/bin/env python3
"""
VIDZTUBE Monero Integration Module
Handles Monero payment processing and wallet interactions
"""

import requests
import json
import time
import sqlite3
from decimal import Decimal
from typing import Dict, Optional, Tuple, List
import logging

logger = logging.getLogger(__name__)

class MoneroIntegration:
    """Monero payment processing integration"""
    
    def __init__(self, wallet_rpc_url: str, daemon_rpc_url: str, wallet_address: str):
        self.wallet_rpc_url = wallet_rpc_url
        self.daemon_rpc_url = daemon_rpc_url
        self.wallet_address = wallet_address
        self.session = requests.Session()
        
    def _make_rpc_call(self, method: str, params: Dict = None, wallet_rpc: bool = True) -> Dict:
        """Make JSON-RPC call to Monero daemon or wallet"""
        url = self.wallet_rpc_url if wallet_rpc else self.daemon_rpc_url
        
        payload = {
            "jsonrpc": "2.0",
            "id": "0",
            "method": method,
            "params": params or {}
        }
        
        try:
            response = self.session.post(url, json=payload, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            if 'error' in result:
                logger.error(f"RPC error: {result['error']}")
                return {'error': result['error']}
            
            return result.get('result', {})
            
        except requests.RequestException as e:
            logger.error(f"RPC request failed: {e}")
            return {'error': str(e)}
    
    def get_balance(self) -> Dict:
        """Get wallet balance"""
        return self._make_rpc_call("get_balance")
    
    def get_address(self) -> Dict:
        """Get wallet address"""
        return self._make_rpc_call("get_address")
    
    def create_address(self, account_index: int = 0, label: str = "") -> Dict:
        """Create new address for payment"""
        params = {
            "account_index": account_index,
            "label": label
        }
        return self._make_rpc_call("create_address", params)
    
    def get_payments(self, payment_id: str = None) -> Dict:
        """Get payments by payment ID"""
        params = {}
        if payment_id:
            params["payment_id"] = payment_id
        
        return self._make_rpc_call("get_payments", params)
    
    def get_transfer_by_txid(self, txid: str) -> Dict:
        """Get transfer details by transaction ID"""
        params = {"txid": txid}
        return self._make_rpc_call("get_transfer_by_txid", params)
    
    def get_block_count(self) -> Dict:
        """Get current block count"""
        return self._make_rpc_call("get_block_count", wallet_rpc=False)
    
    def get_block_hash(self, height: int) -> Dict:
        """Get block hash by height"""
        params = {"height": [height]}
        return self._make_rpc_call("get_block_header_by_height", params, wallet_rpc=False)
    
    def is_tx_confirmed(self, txid: str, required_confirmations: int = 3) -> Tuple[bool, int]:
        """Check if transaction has required confirmations"""
        try:
            result = self.get_transfer_by_txid(txid)
            
            if 'error' in result:
                return False, 0
            
            transfer = result.get('transfer', {})
            current_height = self.get_block_count().get('count', 0)
            tx_height = transfer.get('height', 0)
            
            if tx_height == 0:
                return False, 0
            
            confirmations = current_height - tx_height + 1
            is_confirmed = confirmations >= required_confirmations
            
            return is_confirmed, max(0, confirmations)
            
        except Exception as e:
            logger.error(f"Error checking transaction confirmation: {e}")
            return False, 0
    
    def generate_payment_address(self, label: str = "VIDZTUBE Payment") -> str:
        """Generate a new payment address"""
        try:
            result = self.create_address(label=label)
            
            if 'error' in result:
                logger.error(f"Failed to create address: {result['error']}")
                return self.wallet_address  # Fallback to main address
            
            addresses = result.get('addresses', [])
            if addresses:
                return addresses[0].get('address', self.wallet_address)
            
            return self.wallet_address
            
        except Exception as e:
            logger.error(f"Error generating payment address: {e}")
            return self.wallet_address
    
    def check_incoming_payments(self, address: str, amount_xmr: Decimal, 
                               min_confirmerations: int = 3) -> List[Dict]:
        """Check for incoming payments to specific address"""
        try:
            # Get all incoming transfers
            result = self._make_rpc_call("incoming_transfers", {
                "transfer_type": "all",
                "account_index": 0
            })
            
            if 'error' in result:
                return []
            
            transfers = result.get('transfers', [])
            matching_payments = []
            
            for transfer in transfers:
                if (transfer.get('address') == address and 
                    Decimal(transfer.get('amount', 0)) / Decimal('1000000000000') >= amount_xmr):
                    
                    txid = transfer.get('txid')
                    is_confirmed, confirmations = self.is_tx_confirmed(txid, min_confirmerations)
                    
                    matching_payments.append({
                        'txid': txid,
                        'amount': Decimal(transfer.get('amount', 0)) / Decimal('1000000000000'),
                        'address': address,
                        'confirmed': is_confirmed,
                        'confirmations': confirmations,
                        'timestamp': transfer.get('timestamp', 0)
                    })
            
            return matching_payments
            
        except Exception as e:
            logger.error(f"Error checking incoming payments: {e}")
            return []
    
    def get_xmr_price(self, currency: str = "USD") -> Optional[Decimal]:
        """Get current XMR price in specified currency"""
        try:
            # Use a public API to get XMR price
            response = requests.get(
                f"https://api.coingecko.com/api/v3/simple/price?ids=monero&vs_currencies={currency.lower()}",
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                price = data.get('monero', {}).get(currency.lower())
                return Decimal(str(price)) if price else None
            
            return None
            
        except Exception as e:
            logger.error(f"Error fetching XMR price: {e}")
            return None

class PaymentProcessor:
    """Handles payment processing and database updates"""
    
    def __init__(self, db_path: str, monero_integration: MoneroIntegration):
        self.db_path = db_path
        self.monero = monero_integration
        
    def create_payment_request(self, user_id: int, amount_usd: Decimal, 
                             tokens_to_grant: int) -> Dict:
        """Create a new payment request"""
        
        # Generate unique payment address
        payment_address = self.monero.generate_payment_address()
        
        # Calculate XMR amount
        xmr_price = self.monero.get_xmr_price()
        if not xmr_price:
            xmr_price = Decimal('150.0')  # Fallback price
        
        amount_xmr = amount_usd / xmr_price
        
        # Create payment record
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        transaction_id = secrets.token_hex(16)
        
        cursor.execute('''
            INSERT INTO monero_payments 
            (user_id, transaction_id, payment_address, amount_xmr, amount_usd, tokens_granted)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            user_id,
            transaction_id,
            payment_address,
            float(amount_xmr),
            float(amount_usd),
            tokens_to_grant
        ))
        
        conn.commit()
        conn.close()
        
        return {
            'transaction_id': transaction_id,
            'payment_address': payment_address,
            'amount_xmr': amount_xmr,
            'amount_usd': amount_usd,
            'tokens_granted': tokens_to_grant
        }
    
    def check_payment_status(self, transaction_id: str) -> Dict:
        """Check payment status and update if confirmed"""
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get payment record
        cursor.execute('''
            SELECT * FROM monero_payments WHERE transaction_id = ?
        ''', (transaction_id,))
        
        payment = cursor.fetchone()
        if not payment:
            return {'error': 'Payment not found'}
        
        # Check for incoming payments
        matching_payments = self.monero.check_incoming_payments(
            payment['payment_address'],
            Decimal(payment['amount_xmr'])
        )
        
        if matching_payments:
            # Use the most recent confirmed payment
            confirmed_payment = None
            for mp in matching_payments:
                if mp['confirmed']:
                    confirmed_payment = mp
                    break
            
            if confirmed_payment:
                # Update payment status
                cursor.execute('''
                    UPDATE monero_payments 
                    SET status = 'confirmed', 
                        confirmed_at = CURRENT_TIMESTAMP,
                        confirmations = ?
                    WHERE transaction_id = ?
                ''', (confirmed_payment['confirmations'], transaction_id))
                
                # Update user account
                cursor.execute('''
                    UPDATE users 
                    SET is_premium = 1, 
                        tokens = tokens + ?
                    WHERE id = ?
                ''', (payment['tokens_granted'], payment['user_id']))
                
                conn.commit()
                
                return {
                    'status': 'confirmed',
                    'confirmations': confirmed_payment['confirmations'],
                    'tokens_added': payment['tokens_granted']
                }
            else:
                # Payment detected but not confirmed yet
                cursor.execute('''
                    UPDATE monero_payments 
                    SET confirmations = ?
                    WHERE transaction_id = ?
                ''', (matching_payments[0]['confirmations'], transaction_id))
                
                conn.commit()
                
                return {
                    'status': 'pending',
                    'confirmations': matching_payments[0]['confirmations']
                }
        
        conn.close()
        
        return {
            'status': 'pending',
            'confirmations': 0
        }
    
    def process_pending_payments(self):
        """Process all pending payments"""
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get all pending payments
        cursor.execute('''
            SELECT transaction_id FROM monero_payments 
            WHERE status = 'pending'
        ''')
        
        pending_payments = cursor.fetchall()
        conn.close()
        
        processed = 0
        confirmed = 0
        
        for payment in pending_payments:
            result = self.check_payment_status(payment['transaction_id'])
            processed += 1
            
            if result.get('status') == 'confirmed':
                confirmed += 1
        
        return {
            'processed': processed,
            'confirmed': confirmed
        }

def main():
    """Example usage and testing"""
    
    # Initialize Monero integration
    monero = MoneroIntegration(
        wallet_rpc_url="http://localhost:18082/json_rpc",
        daemon_rpc_url="http://localhost:18081/json_rpc",
        wallet_address=""
    )
    
    # Check wallet balance
    balance = monero.get_balance()
    print(f"Wallet balance: {balance}")
    
    # Get XMR price
    price = monero.get_xmr_price()
    print(f"XMR price: ${price}")
    
    # Test payment processing
    processor = PaymentProcessor("data/vidztube.db", monero)
    
    # Create test payment
    payment = processor.create_payment_request(
        user_id=1,
        amount_usd=Decimal('10.00'),
        tokens_to_grant=1000
    )
    
    print(f"Payment created: {payment}")

if __name__ == "__main__":
    main()