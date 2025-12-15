from pydobotplus import Dobot

CELL_SIZE_X = 0
CELL_SIZE_Y = 0
UP_Z = -55
DOWN_Z = -59

def connectDobot() -> Dobot:
    try:
        return Dobot("COM3")
    except Exception as e:
        print("Error connecting to Dobot, maybe it's disconnected?")
        exit(1)

def moveDobot(solutionPath) -> None:
    dobot = connectDobot()
    
    dobot.move_to(250, 0, 10)
    dobot.home()

    for cell in solutionPath:
        x = cell[1] * CELL_SIZE_X
        y = cell[0] * CELL_SIZE_Y

        dobot.move_to(x, y, DOWN_Z)
        dobot.move_to(x, y, UP_Z)
        dobot.move_to(x, y, DOWN_Z)