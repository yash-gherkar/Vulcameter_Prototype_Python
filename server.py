from flask import Flask, request, Response
from flask_cors import CORS  # 
import subprocess, json

app = Flask(__name__)
CORS(app)  #Allow cross-origin access

@app.route('/generate-plot', methods=['POST'])  # Only accepts POST
def generate_plot():
    data = request.get_json()
    try:
        proc = subprocess.Popen(
            ['python', 'plot_from_cli.py'],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        stdout, stderr = proc.communicate(json.dumps(data))
        if proc.returncode != 0:
            return f"Error: {stderr}", 500
        return Response(stdout, mimetype='text/html')
    except Exception as e:
        return f"Server error: {str(e)}", 500

if __name__ == '__main__':
    app.run(debug=True)
