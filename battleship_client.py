import socket
import json
import threading
import tkinter as tk
from tkinter import messagebox, ttk
import random
import string

class BattleshipClient:
    def __init__(self, root):
        self.root = root
        self.root.title("Battleship Game")
        self.root.geometry("1200x700")
        self.root.configure(bg='#1a1a2e')
        
        # Network
        self.socket = None
        self.player_id = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
        self.opponent_id = None
        self.connected = False
        
        # Game state
        self.my_board = [[None for _ in range(10)] for _ in range(10)]
        self.opponent_board = [[None for _ in range(10)] for _ in range(10)]
        self.my_turn = False
        self.game_started = False
        self.ships_placed = False
        
        # Ships
        self.SHIPS = {
            'Carrier': 5,
            'Battleship': 4,
            'Cruiser': 3,
            'Submarine': 3,
            'Destroyer': 2
        }
        self.placed_ships = {}
        self.current_ship = None
        self.ship_orientation = 'horizontal'
        
        # Colors
        self.COLORS = {
            'water': '#0077be',
            'ship': '#4a4a4a',
            'hit': '#ff4444',
            'miss': '#ffffff',
            'hover': '#00a8e8'
        }
        
        self.setup_ui()
    
    def setup_ui(self):
        # Title
        title = tk.Label(self.root, text="⚓ BATTLESHIP ⚓", 
                        font=('Arial', 28, 'bold'), 
                        bg='#1a1a2e', fg='#00d4ff')
        title.pack(pady=10)
        
        # Connection frame
        self.conn_frame = tk.Frame(self.root, bg='#1a1a2e')
        self.conn_frame.pack(pady=10)
        
        tk.Label(self.conn_frame, text="Server:", 
                font=('Arial', 12), bg='#1a1a2e', fg='white').grid(row=0, column=0, padx=5)
        self.host_entry = tk.Entry(self.conn_frame, font=('Arial', 12), width=15)
        self.host_entry.insert(0, 'localhost')
        self.host_entry.grid(row=0, column=1, padx=5)
        
        tk.Label(self.conn_frame, text="Port:", 
                font=('Arial', 12), bg='#1a1a2e', fg='white').grid(row=0, column=2, padx=5)
        self.port_entry = tk.Entry(self.conn_frame, font=('Arial', 12), width=8)
        self.port_entry.insert(0, '5555')
        self.port_entry.grid(row=0, column=3, padx=5)
        
        self.connect_btn = tk.Button(self.conn_frame, text="Connect", 
                                     font=('Arial', 12, 'bold'),
                                     bg='#00d4ff', fg='black',
                                     command=self.connect_to_server)
        self.connect_btn.grid(row=0, column=4, padx=10)
        
        # Status label
        self.status_label = tk.Label(self.root, text="Not connected", 
                                     font=('Arial', 14), 
                                     bg='#1a1a2e', fg='#ffaa00')
        self.status_label.pack(pady=5)
        
        # Game frame
        self.game_frame = tk.Frame(self.root, bg='#1a1a2e')
        self.game_frame.pack(pady=10)
        
        # Left side - My board
        left_frame = tk.Frame(self.game_frame, bg='#1a1a2e')
        left_frame.grid(row=0, column=0, padx=20)
        
        tk.Label(left_frame, text="YOUR FLEET", 
                font=('Arial', 16, 'bold'), 
                bg='#1a1a2e', fg='#00d4ff').pack()
        
        self.my_board_frame = tk.Frame(left_frame, bg='#0f0f1e', bd=3, relief='raised')
        self.my_board_frame.pack(pady=10)
        
        self.my_cells = []
        for i in range(10):
            row = []
            for j in range(10):
                cell = tk.Button(self.my_board_frame, width=3, height=1,
                               bg=self.COLORS['water'],
                               font=('Arial', 10, 'bold'))
                cell.grid(row=i, column=j, padx=1, pady=1)
                cell.bind('<Enter>', lambda e, r=i, c=j: self.on_my_board_hover(r, c))
                cell.bind('<Leave>', lambda e, r=i, c=j: self.on_my_board_leave(r, c))
                cell.bind('<Button-1>', lambda e, r=i, c=j: self.on_my_board_click(r, c))
                row.append(cell)
            self.my_cells.append(row)
        
        # Ship placement controls
        self.ship_frame = tk.Frame(left_frame, bg='#1a1a2e')
        self.ship_frame.pack(pady=10)
        
        tk.Label(self.ship_frame, text="Place Ships:", 
                font=('Arial', 12, 'bold'), 
                bg='#1a1a2e', fg='white').pack()
        
        self.ship_buttons = {}
        for ship_name, size in self.SHIPS.items():
            btn = tk.Button(self.ship_frame, 
                          text=f"{ship_name} ({size})",
                          font=('Arial', 10),
                          bg='#4a4a4a', fg='white',
                          width=15,
                          command=lambda n=ship_name: self.select_ship(n))
            btn.pack(pady=2)
            self.ship_buttons[ship_name] = btn
        
        self.rotate_btn = tk.Button(self.ship_frame, 
                                    text="Rotate (R)",
                                    font=('Arial', 10, 'bold'),
                                    bg='#00d4ff', fg='black',
                                    command=self.rotate_ship)
        self.rotate_btn.pack(pady=5)
        
        self.random_btn = tk.Button(self.ship_frame,
                                    text="Random Placement",
                                    font=('Arial', 10, 'bold'),
                                    bg='#ffaa00', fg='black',
                                    command=self.random_placement)
        self.random_btn.pack(pady=5)
        
        self.ready_btn = tk.Button(self.ship_frame,
                                   text="Ready!",
                                   font=('Arial', 12, 'bold'),
                                   bg='#00ff88', fg='black',
                                   state='disabled',
                                   command=self.send_ready)
        self.ready_btn.pack(pady=10)
        
        # Right side - Opponent board
        right_frame = tk.Frame(self.game_frame, bg='#1a1a2e')
        right_frame.grid(row=0, column=1, padx=20)
        
        tk.Label(right_frame, text="ENEMY WATERS", 
                font=('Arial', 16, 'bold'), 
                bg='#1a1a2e', fg='#ff4444').pack()
        
        self.opp_board_frame = tk.Frame(right_frame, bg='#0f0f1e', bd=3, relief='raised')
        self.opp_board_frame.pack(pady=10)
        
        self.opp_cells = []
        for i in range(10):
            row = []
            for j in range(10):
                cell = tk.Button(self.opp_board_frame, width=3, height=1,
                               bg=self.COLORS['water'],
                               font=('Arial', 10, 'bold'),
                               state='disabled',
                               command=lambda r=i, c=j: self.attack(r, c))
                cell.grid(row=i, column=j, padx=1, pady=1)
                row.append(cell)
            self.opp_cells.append(row)
        
        # Info panel
        info_frame = tk.Frame(right_frame, bg='#1a1a2e')
        info_frame.pack(pady=10)
        
        self.turn_label = tk.Label(info_frame, text="", 
                                   font=('Arial', 14, 'bold'),
                                   bg='#1a1a2e', fg='#ffaa00')
        self.turn_label.pack()
        
        self.root.bind('<KeyPress-r>', lambda e: self.rotate_ship())
        self.root.bind('<KeyPress-R>', lambda e: self.rotate_ship())
    
    def connect_to_server(self):
        host = self.host_entry.get()
        port = int(self.port_entry.get())
        
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((host, port))
            self.connected = True
            
            # Send registration
            self.send_message({'type': 'register', 'player_id': self.player_id})
            
            # Start listening thread
            thread = threading.Thread(target=self.listen_to_server, daemon=True)
            thread.start()
            
            self.status_label.config(text="Connected! Waiting for opponent...", fg='#00ff88')
            self.connect_btn.config(state='disabled')
            
        except Exception as e:
            messagebox.showerror("Connection Error", f"Could not connect to server: {e}")
    
    def listen_to_server(self):
        try:
            while self.connected:
                data = self.socket.recv(4096).decode('utf-8')
                if not data:
                    break
                
                message = json.loads(data)
                self.root.after(0, self.handle_message, message)
        except Exception as e:
            print(f"Error: {e}")
            self.root.after(0, self.on_disconnect)
    
    def handle_message(self, message):
        msg_type = message.get('type')
        
        if msg_type == 'registered':
            pass
        
        elif msg_type == 'game_found':
            self.opponent_id = message['opponent']
            self.status_label.config(text=f"Opponent found! Place your ships.", fg='#00ff88')
        
        elif msg_type == 'game_start':
            self.game_started = True
            self.my_turn = message['your_turn']
            self.enable_opponent_board()
            self.update_turn_display()
        
        elif msg_type == 'attack_result':
            self.process_attack_result(message)
        
        elif msg_type == 'opponent_attack':
            self.process_opponent_attack(message)
        
        elif msg_type == 'opponent_disconnected':
            messagebox.showinfo("Game Over", "Opponent disconnected!")
            self.on_disconnect()
        
        elif msg_type == 'error':
            messagebox.showerror("Error", message['message'])
    
    def select_ship(self, ship_name):
        if ship_name in self.placed_ships:
            return
        self.current_ship = ship_name
        for name, btn in self.ship_buttons.items():
            if name == ship_name:
                btn.config(bg='#00ff88')
            elif name not in self.placed_ships:
                btn.config(bg='#4a4a4a')
    
    def rotate_ship(self):
        self.ship_orientation = 'vertical' if self.ship_orientation == 'horizontal' else 'horizontal'
    
    def on_my_board_hover(self, row, col):
        if not self.current_ship or self.ships_placed:
            return
        
        size = self.SHIPS[self.current_ship]
        cells = self.get_ship_cells(row, col, size, self.ship_orientation)
        
        if cells and self.can_place_ship(cells):
            for r, c in cells:
                self.my_cells[r][c].config(bg=self.COLORS['hover'])
    
    def on_my_board_leave(self, row, col):
        if not self.current_ship or self.ships_placed:
            return
        
        size = self.SHIPS[self.current_ship]
        cells = self.get_ship_cells(row, col, size, self.ship_orientation)
        
        if cells:
            for r, c in cells:
                if self.my_board[r][c] is None:
                    self.my_cells[r][c].config(bg=self.COLORS['water'])
    
    def on_my_board_click(self, row, col):
        if not self.current_ship or self.ships_placed:
            return
        
        size = self.SHIPS[self.current_ship]
        cells = self.get_ship_cells(row, col, size, self.ship_orientation)
        
        if cells and self.can_place_ship(cells):
            self.place_ship(self.current_ship, cells)
    
    def get_ship_cells(self, row, col, size, orientation):
        cells = []
        for i in range(size):
            if orientation == 'horizontal':
                r, c = row, col + i
            else:
                r, c = row + i, col
            
            if 0 <= r < 10 and 0 <= c < 10:
                cells.append((r, c))
            else:
                return None
        return cells
    
    def can_place_ship(self, cells):
        for r, c in cells:
            if self.my_board[r][c] is not None:
                return False
        return True
    
    def place_ship(self, ship_name, cells):
        for r, c in cells:
            self.my_board[r][c] = ship_name
            self.my_cells[r][c].config(bg=self.COLORS['ship'], text='■')
        
        self.placed_ships[ship_name] = cells
        self.ship_buttons[ship_name].config(bg='#00ff88', state='disabled')
        self.current_ship = None
        
        if len(self.placed_ships) == 5:
            self.ready_btn.config(state='normal')
    
    def random_placement(self):
        # Clear existing ships
        for ship_name in list(self.placed_ships.keys()):
            cells = self.placed_ships[ship_name]
            for r, c in cells:
                self.my_board[r][c] = None
                self.my_cells[r][c].config(bg=self.COLORS['water'], text='')
            self.ship_buttons[ship_name].config(bg='#4a4a4a', state='normal')
        
        self.placed_ships.clear()
        
        # Place ships randomly
        for ship_name, size in self.SHIPS.items():
            placed = False
            attempts = 0
            while not placed and attempts < 100:
                row = random.randint(0, 9)
                col = random.randint(0, 9)
                orientation = random.choice(['horizontal', 'vertical'])
                cells = self.get_ship_cells(row, col, size, orientation)
                
                if cells and self.can_place_ship(cells):
                    self.place_ship(ship_name, cells)
                    placed = True
                attempts += 1
    
    def send_ready(self):
        ships_data = []
        for ship_name, cells in self.placed_ships.items():
            ships_data.append({
                'name': ship_name,
                'cells': cells
            })
        
        self.send_message({
            'type': 'place_ships',
            'player_id': self.player_id,
            'ships': ships_data
        })
        
        self.ships_placed = True
        self.ready_btn.config(state='disabled')
        self.status_label.config(text="Waiting for opponent...", fg='#ffaa00')
        
        # Disable ship placement
        for btn in self.ship_buttons.values():
            btn.config(state='disabled')
        self.rotate_btn.config(state='disabled')
        self.random_btn.config(state='disabled')
    
    def enable_opponent_board(self):
        for row in self.opp_cells:
            for cell in row:
                cell.config(state='normal')
    
    def attack(self, row, col):
        if not self.my_turn or not self.game_started:
            return
        
        if self.opponent_board[row][col] is not None:
            return
        
        self.send_message({
            'type': 'attack',
            'player_id': self.player_id,
            'row': row,
            'col': col
        })
    
    def process_attack_result(self, message):
        row = message['row']
        col = message['col']
        hit = message['hit']
        
        self.opponent_board[row][col] = 'hit' if hit else 'miss'
        
        if hit:
            self.opp_cells[row][col].config(bg=self.COLORS['hit'], text='💥')
        else:
            self.opp_cells[row][col].config(bg=self.COLORS['miss'], text='○')
        
        if message.get('game_over'):
            if message.get('winner'):
                messagebox.showinfo("Victory!", "You won the battle! 🎉")
            self.game_started = False
        else:
            self.my_turn = message.get('your_turn', False)
            self.update_turn_display()
    
    def process_opponent_attack(self, message):
        row = message['row']
        col = message['col']
        hit = message['hit']
        
        if hit:
            self.my_cells[row][col].config(bg=self.COLORS['hit'], text='💥')
        else:
            self.my_cells[row][col].config(bg=self.COLORS['miss'], text='○')
        
        if message.get('game_over'):
            if not message.get('winner'):
                messagebox.showinfo("Defeat", "You lost the battle.")
            self.game_started = False
        else:
            self.my_turn = message.get('your_turn', False)
            self.update_turn_display()
    
    def update_turn_display(self):
        if self.my_turn:
            self.turn_label.config(text="🎯 YOUR TURN - Attack!", fg='#00ff88')
        else:
            self.turn_label.config(text="⏳ Opponent's Turn", fg='#ffaa00')
    
    def send_message(self, message):
        if self.socket:
            try:
                self.socket.send(json.dumps(message).encode('utf-8'))
            except Exception as e:
                print(f"Send error: {e}")
    
    def on_disconnect(self):
        self.connected = False
        self.status_label.config(text="Disconnected", fg='#ff4444')

if __name__ == '__main__':
    root = tk.Tk()
    client = BattleshipClient(root)
    root.mainloop()