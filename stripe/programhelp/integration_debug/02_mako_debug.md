# Stripe VO: Mako Framework Debugging

**Source:**
- https://programhelp.net/en/vo/stripe-vo-experience-from-accountant-to-stripe-offer/
- https://programhelp.net/en/vo/stripe-vo-interview-experience-sharing/
- https://programhelp.net/en/vo/stripe-sde-interview-experience-guide/

**Round Type:** Debug (45-60 minutes)

---

## Problem Description

You are given an open-source code repository (often `mako` or `requests` library) 
with intentionally introduced bugs. Your task is to:

1. Read and understand the codebase
2. Identify the bugs based on failing tests
3. Fix the bugs and make all tests pass

---

## Common Bug Patterns in Mako Debug Round

### Bug 1: Directory vs File Path Handling

**Issue:** The program doesn't check if a file path is a directory.

```python
# BUGGY CODE
def process_path(path):
    # Directly treats path as directory
    for item in os.listdir(path):  # Crashes if path is a file!
        process_item(item)
```

**FIX:**
```python
import os

def process_path(path):
    # Check if path is a directory first
    if os.path.isdir(path):
        for item in os.listdir(path):
            process_item(os.path.join(path, item))
    elif os.path.isfile(path):
        process_file(path)
    else:
        raise ValueError(f"Invalid path: {path}")
```

---

### Bug 2: Missing AST Node Visitor

**Issue:** Missing handler function for specific AST (Abstract Syntax Tree) nodes.

Mako parses templates into an AST. If a specific node type doesn't have a 
corresponding `visit_*` method, parsing fails.

```python
# BUGGY CODE - Missing visitor for TextNode
class TemplateVisitor:
    def visit_CodeNode(self, node):
        return self.process_code(node)
    
    def visit_ExpressionNode(self, node):
        return self.process_expression(node)
    
    # Missing: visit_TextNode!
```

**FIX:**
```python
class TemplateVisitor:
    def visit_CodeNode(self, node):
        return self.process_code(node)
    
    def visit_ExpressionNode(self, node):
        return self.process_expression(node)
    
    def visit_TextNode(self, node):
        """Handle plain text nodes"""
        return node.text
    
    def generic_visit(self, node):
        """Fallback for unhandled node types"""
        return ""
```

---

### Bug 3: Incorrect String Escaping

**Issue:** Template content not properly escaped.

```python
# BUGGY CODE
def render_template(template, context):
    for key, value in context.items():
        template = template.replace(f"${{{key}}}", value)  # Wrong!
    return template
```

**FIX:**
```python
import html

def render_template(template, context):
    for key, value in context.items():
        # Properly escape HTML entities
        escaped_value = html.escape(str(value))
        template = template.replace(f"${{{key}}}", escaped_value)
    return template
```

---

### Bug 4: Encoding Issues

**Issue:** File encoding not specified when reading templates.

```python
# BUGGY CODE
def load_template(path):
    with open(path) as f:  # Missing encoding!
        return f.read()
```

**FIX:**
```python
def load_template(path):
    with open(path, encoding='utf-8') as f:
        return f.read()
```

---

## Preparation Strategy

### 1. Familiarize with Mako
```bash
pip install mako
```

Read the basics:
- Template syntax: `${variable}`, `% for`, `% if`
- How templates are parsed into AST
- Compilation process

### 2. Understand Visitor Pattern
```python
class NodeVisitor:
    def visit(self, node):
        method_name = f'visit_{type(node).__name__}'
        visitor = getattr(self, method_name, self.generic_visit)
        return visitor(node)
    
    def generic_visit(self, node):
        raise NotImplementedError(f"No visitor for {type(node).__name__}")
```

### 3. Practice Reading Unfamiliar Code
- Clone small open-source projects
- Read code without running it first
- Trace execution flow mentally
- Use debugger to step through

### 4. Know Common Python Pitfalls
- `os.path` vs `pathlib`
- File encoding (UTF-8)
- None checks before attribute access
- List/dict mutation during iteration

---

## Debug Workflow

1. **Run tests first** - See what's failing
   ```bash
   pytest -v
   ```

2. **Read error messages carefully**
   - Stack trace shows exact failure point
   - Exception type tells you what went wrong

3. **Trace backwards from failure**
   - Find the line that crashed
   - Understand what that line expected
   - Find where the expectation was violated

4. **Make minimal fixes**
   - Don't rewrite entire functions
   - Fix only what's broken
   - Verify tests pass after each fix

---

## Example Debug Session

```bash
# 1. Run tests
$ pytest tests/

# Output:
FAILED tests/test_template.py::test_file_processing - 
    OSError: [Errno 20] Not a directory: '/path/to/file.txt'

# 2. Find the failing code
$ grep -r "listdir" src/

# 3. Identify the bug
# Line 45 in processor.py: os.listdir(path) without checking if it's a dir

# 4. Fix
# Add: if os.path.isdir(path): before listdir

# 5. Re-run tests
$ pytest tests/
# All pass!
```

---

## Common Pitfalls

1. **Changing too much code** - Stripe wants minimal, targeted fixes
2. **Not reading the full error** - Stack traces contain valuable info
3. **Ignoring test names** - Test names describe expected behavior
4. **Unfamiliar with Python stdlib** - Know `os.path`, `re`, `json`
5. **Not communicating** - Explain your debugging process aloud

---

## Interview Tips

- **Think aloud** - Share your debugging thought process
- **Use print/logging** - Show intermediate values
- **Check imports** - Missing imports are common bugs
- **Verify edge cases** - Empty strings, None values, empty lists
- **Time management** - Don't spend too long on one bug











