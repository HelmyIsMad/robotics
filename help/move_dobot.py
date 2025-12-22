from pydobotplus import Dobot

CELL_SIZE_X = 6.12
CELL_SIZE_Y = 8.74
UP_Z = -55
DOWN_Z = -55
STARTING_POS = [283.44,85.77,-59.5]
CONNECTION_COM = 8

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
    
    move(dobot, 250, 0, 30)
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