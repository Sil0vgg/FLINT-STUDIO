# Getting started with FLINT

FLINT source files use the **`.FLINT`** extension. Open **FLINT Studio**, press **Ctrl+N**, type a program,
and press **F5** to run it. From a terminal: `flint run hello.FLINT`.

## Studio at a glance

| Action | Shortcut |
| --- | --- |
| Run / Stop | F5 / Shift+F5 |
| Suggestions (they also appear as you type) | Ctrl+Space |
| Go to definition | F12 or Ctrl+Click |
| Find in file / in folder | Ctrl+F / Ctrl+Shift+F |
| Toggle comment | Ctrl+/ |
| Open / Save / Close tab | Ctrl+O / Ctrl+S / Ctrl+W |
| Toggle side bar / bottom panel | Ctrl+B / Ctrl+J |

While you type, background workers analyse your code: they offer completions that depend on context (for example
`player.` lists that object's fields and methods), show the signature of the function you are calling in the status bar,
and report syntax errors and unused variables or imports in the **Problems** panel.

## The language

Blocks are indented with 4 spaces. `#` starts a comment.

```
name = "Sil0v"
age: integer = 18            # optional type, checked when declared
print("Hello, " + name)
print("Age:", age)           # print accepts many values
```

`+` joins text with text only. Convert numbers first: `"Age: " + convert(age, "string")`.

### Conditions and loops
```
if age >= 18 and name != "":
    print("Adult")
elif age > 12:
    print("Teen")
else:
    print("Kid")

for i in 5:                  # 0 to 4
    print(i)
for item in [10, 20, 30]:
    print(item)
while age < 21:
    age += 1                 # break and continue work too
```

### Functions
```
function greet(who, greeting = "Hello"):
    return greeting + ", " + who

print(greet("Sil0v"))
print(greet("Sil0v", greeting = "Hey"))
```

### Collections
```
nums = [10, 20, 30]
nums.push(40)
print(nums[0], nums[-1], length(nums))

player = {"name": "Sil0v", "hp": 100}
player["hp"] -= 25
print(player.keys())
```

### Classes
Fields are declared at the top of the class and used by bare name inside methods.
```
class Player:
    health = 100
    name = ""

    function init(n):
        name = n

    function damage(amount):
        health -= amount

p = Player("Sil0v")
p.damage(25)
print(p.name, p.health)
```

### Errors
```
try:
    x = 1 / 0
catch e:
    print("caught:", e)

throw "custom error"
```

### Modules
```
import math
import filesystem
import windows               # built in, no file needed
import helper                # loads helper.FLINT from the same folder
```
Built-in modules: `math`, `strings`, `filesystem`, `time`, `json`, `http`, `web`, `graphics`, `ui`, `audio`, `windows`. See [modules.md](modules.md).

Built-in functions: `print`, `input`, `type`, `length`, `range`, `convert`, `assert`, `panic`, `format`, `sqrt`, `pow`,
`sin`, `cos`, `tan`, `floor`, `ceil`, `round`, `random`, `abs`, `min`, `max`, `upper`, `lower`, `trim`, `replace`,
`split`, `join`.

## Things to know
* Variables assigned inside a function are local. To change a top-level variable from inside a function, declare it first with `global score`. Using `score += 1` on an outer variable without `global` is an error with a hint. Class fields assigned inside a method change the field, if it was declared in the class.
* The keyword is `elif`, not `else if`.
* Not implemented yet: inheritance, threads, a package manager, a debugger, and native compilation.
  FLINT currently runs through an interpreter.
