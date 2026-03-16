# multiplayer-battleship

A networked multiplayer Battleship game built with Python socket programming 
and real-time TCP communication.

## Architecture
- **battleship_server.py** — Hosts the game, handles matchmaking, manages 
  game state, and processes player actions across a multi-threaded architecture
- **battleship_client.py** — Connects to the server, handles player input, 
  and displays the game board in real time

## Features
- Real-time TCP communication via Python sockets
- Automatic matchmaking for two players
- Turn-based gameplay with ship placement validation
- Win condition detection across a 10x10 grid
- JSON message protocol for synchronized game state

## How to Run
1. Install the latest version of Python
2. Start the server: `python battleship_server.py`
3. In two separate terminals, connect clients: `python battleship_client.py`
4. Follow the prompts to place ships and start playing

## Technologies
Python, Sockets, TCP, Multithreading, JSON
```
