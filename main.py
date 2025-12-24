def main():
    from help.image_to_grid import imageToGrid
    from help.solve_grid import SolveGrid
    from help.move_dobot import moveDobot

    IMAGE_PATH = "maze3.png"

    grid = imageToGrid(
        IMAGE_PATH,
        # save_debug=True
    )
    # print(*grid, sep='\n')
    solution = SolveGrid(grid)
    print(*solution, sep='\n')

    moveDobot(solution)

if __name__ == "__main__":
    main()