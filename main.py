# imports
from image_to_grid import imageToGrid
from solve_grid import SolveGrid
from move_dobot import moveDobot

IMAGE_PATH = "maze0.png"

grid = imageToGrid(
    IMAGE_PATH,
    # save_debug=True
)
solution = SolveGrid(grid)
moveDobot(solution)