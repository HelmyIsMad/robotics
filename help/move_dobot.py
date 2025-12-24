from pydobotplus import Dobot

CELL_SIZE_X = 6.74
CELL_SIZE_Y = 7.88
DOWN_Z = -60.2
UP_Z = DOWN_Z + 0.5
STARTING_POS = [
    284.89, 
    82.68,
]
CONNECTION_COM = 4

def connectDobot() -> Dobot:
    try:
        return Dobot(f"COM{CONNECTION_COM}")
    except Exception as e:
        print("Error connecting to Dobot, maybe it's disconnected?")
        exit(1)

def move(dobot: Dobot, x, y, z):
    dobot.move_to(x, y, z, 0)

def moveDobot(solutionPath) -> None:
    dobot = connectDobot()
    dobot.speed(100, 200)
    
    move(dobot, 200, 0, 30)
    dobot.home()
    
    move(dobot, STARTING_POS[0] , STARTING_POS[1] , UP_Z)
    # print(solutionPath)
    for cell in solutionPath:
        x = STARTING_POS[0] - cell[0] * CELL_SIZE_X
        y = STARTING_POS[1] - cell[1] * CELL_SIZE_Y
        print(x,y)
        move(dobot, x, y, DOWN_Z)
        move(dobot, x, y, UP_Z)
        move(dobot, x, y, DOWN_Z)

    move(dobot, 200, 0, 30)

if __name__ == "__main__":
    import os
    import subprocess
    path = os.path.abspath(__file__)
    dir_path = os.path.dirname(os.path.dirname(path))
    
    subprocess.run(["python", os.path.join(dir_path, "main.py")])