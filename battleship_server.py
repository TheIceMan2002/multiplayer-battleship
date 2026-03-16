import socket
import json
import threading
import time
from typing import Dict, List, Tuple, Optional

class BattleshipServer:
    def __init__(self, host='localhost', port=5555):
        self.host = host
        self.port = port
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        # Game state
        self.players: Dict[str, dict] = {}
        self.games: Dict[str, dict] = {}
        self.waiting_player: Optional[str] = None
        self.player_sockets: Dict[str, socket.socket] = {}
        
        # Ship configuration
        self.SHIPS = {
            'Carrier': 5,
            'Battleship': 4,
            'Cruiser': 3,
            'Submarine': 3,
            'Destroyer': 2
        }
        
    def start(self):
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen(5)
        print(f"Server started on {self.host}:{self.port}")
        
        while True:
            client_socket, address = self.server_socket.accept()
            print(f"New connection from {address}")
            thread = threading.Thread(target=self.handle_client, args=(client_socket,))
            thread.start()
    
    def handle_client(self, client_socket: socket.socket):
        player_id = None
        try:
            while True:
                data = client_socket.recv(4096).decode('utf-8')
                if not data:
                    break
                
                message = json.loads(data)
                msg_type = message.get('type')
                
                if msg_type == 'register':
                    player_id = message['player_id']
                    self.register_player(player_id, client_socket)
                    
                elif msg_type == 'place_ships':
                    self.place_ships(message['player_id'], message['ships'])
                    
                elif msg_type == 'attack':
                    self.process_attack(message['player_id'], message['row'], message['col'])
                    
        except Exception as e:
            print(f"Error handling client: {e}")
        finally:
            if player_id:
                self.disconnect_player(player_id)
            client_socket.close()
    
    def register_player(self, player_id: str, client_socket: socket.socket):
        self.players[player_id] = {
            'ready': False,
            'board': [[None for _ in range(10)] for _ in range(10)],
            'opponent_view': [[None for _ in range(10)] for _ in range(10)],
            'ships': {},
            'game_id': None
        }
        self.player_sockets[player_id] = client_socket
        
        if self.waiting_player is None:
            self.waiting_player = player_id
            self.send_message(player_id, {
                'type': 'registered',
                'player_id': player_id,
                'status': 'waiting'
            })
        else:
            # Create a new game
            game_id = f"{self.waiting_player}_vs_{player_id}"
            self.games[game_id] = {
                'player1': self.waiting_player,
                'player2': player_id,
                'current_turn': self.waiting_player,
                'status': 'setup'
            }
            
            self.players[self.waiting_player]['game_id'] = game_id
            self.players[player_id]['game_id'] = game_id
            
            self.send_message(self.waiting_player, {
                'type': 'game_found',
                'game_id': game_id,
                'opponent': player_id
            })
            
            self.send_message(player_id, {
                'type': 'game_found',
                'game_id': game_id,
                'opponent': self.waiting_player
            })
            
            self.waiting_player = None
    
    def place_ships(self, player_id: str, ships: List[dict]):
        if player_id not in self.players:
            return
        
        player = self.players[player_id]
        
        # Validate ship placement
        if not self.validate_ships(ships):
            self.send_message(player_id, {
                'type': 'error',
                'message': 'Invalid ship placement'
            })
            return
        
        # Place ships on board
        for ship in ships:
            name = ship['name']
            cells = ship['cells']
            for row, col in cells:
                player['board'][row][col] = name
            player['ships'][name] = {
                'cells': cells,
                'hits': 0,
                'sunk': False
            }
        
        player['ready'] = True
        
        # Check if both players are ready
        game_id = player['game_id']
        if game_id and game_id in self.games:
            game = self.games[game_id]
            p1_ready = self.players[game['player1']]['ready']
            p2_ready = self.players[game['player2']]['ready']
            
            if p1_ready and p2_ready:
                game['status'] = 'playing'
                self.send_message(game['player1'], {
                    'type': 'game_start',
                    'your_turn': True
                })
                self.send_message(game['player2'], {
                    'type': 'game_start',
                    'your_turn': False
                })
    
    def validate_ships(self, ships: List[dict]) -> bool:
        if len(ships) != 5:
            return False
        
        ship_names = {ship['name'] for ship in ships}
        if ship_names != set(self.SHIPS.keys()):
            return False
        
        for ship in ships:
            if len(ship['cells']) != self.SHIPS[ship['name']]:
                return False
        
        return True
    
    def process_attack(self, player_id: str, row: int, col: int):
        if player_id not in self.players:
            return
        
        player = self.players[player_id]
        game_id = player['game_id']
        
        if not game_id or game_id not in self.games:
            return
        
        game = self.games[game_id]
        
        # Check if it's player's turn
        if game['current_turn'] != player_id:
            self.send_message(player_id, {
                'type': 'error',
                'message': 'Not your turn'
            })
            return
        
        # Get opponent
        opponent_id = game['player2'] if player_id == game['player1'] else game['player1']
        opponent = self.players[opponent_id]
        
        # Check if already attacked this cell
        if player['opponent_view'][row][col] is not None:
            self.send_message(player_id, {
                'type': 'error',
                'message': 'Already attacked this cell'
            })
            return
        
        # Process attack
        target_cell = opponent['board'][row][col]
        is_hit = target_cell is not None
        
        player['opponent_view'][row][col] = 'hit' if is_hit else 'miss'
        
        result = {
            'row': row,
            'col': col,
            'hit': is_hit,
            'sunk': False,
            'ship_name': None
        }
        
        if is_hit:
            ship_name = target_cell
            opponent['ships'][ship_name]['hits'] += 1
            
            # Check if ship is sunk
            ship_size = self.SHIPS[ship_name]
            if opponent['ships'][ship_name]['hits'] == ship_size:
                opponent['ships'][ship_name]['sunk'] = True
                result['sunk'] = True
                result['ship_name'] = ship_name
        
        # Check for game over
        all_sunk = all(ship['sunk'] for ship in opponent['ships'].values())
        
        if all_sunk:
            self.send_message(player_id, {
                'type': 'attack_result',
                **result,
                'game_over': True,
                'winner': True
            })
            self.send_message(opponent_id, {
                'type': 'opponent_attack',
                **result,
                'game_over': True,
                'winner': False
            })
            game['status'] = 'finished'
        else:
            # Switch turns
            game['current_turn'] = opponent_id
            
            self.send_message(player_id, {
                'type': 'attack_result',
                **result,
                'your_turn': False
            })
            self.send_message(opponent_id, {
                'type': 'opponent_attack',
                **result,
                'your_turn': True
            })
    
    def send_message(self, player_id: str, message: dict):
        if player_id in self.player_sockets:
            try:
                self.player_sockets[player_id].send(json.dumps(message).encode('utf-8'))
            except Exception as e:
                print(f"Error sending message to {player_id}: {e}")
    
    def disconnect_player(self, player_id: str):
        if player_id in self.players:
            game_id = self.players[player_id]['game_id']
            if game_id and game_id in self.games:
                game = self.games[game_id]
                opponent_id = game['player2'] if player_id == game['player1'] else game['player1']
                self.send_message(opponent_id, {
                    'type': 'opponent_disconnected'
                })
            
            del self.players[player_id]
        
        if player_id in self.player_sockets:
            del self.player_sockets[player_id]
        
        if self.waiting_player == player_id:
            self.waiting_player = None

if __name__ == '__main__':
    server = BattleshipServer(host='0.0.0.0', port=5555)
    server.start()