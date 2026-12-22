from flask import Flask, request, jsonify, render_template
from nlpop import nlp, nlpdes
from graph1 import run
import logging

log = logging.getLogger(__name__)
app = Flask(__name__)


@app.route('/')
def index():
    return render_template("index.html")


@app.route('/process_data', methods=['POST'])
def handle_process_data():
    data = request.get_json()
    user_input = data['input_data']['key1']
    source = data.get('source', 'voice')
    log.info("Received input: %r (source=%s)", user_input, source)
    try:
        expression = nlp(user_input)
        if expression == "please repeat again":
            raise ValueError(f"Could not parse input {user_input!r}")
        description = nlpdes(expression)
        log.info("Expression: %r | Description: %r", expression, description)
        graph_data = run(expression)
        return jsonify({
            'output_data': expression,
            'description': description,
            'graph': graph_data,
        })
    except Exception as exc:
        log.exception("Error processing input %r: %s", user_input, exc)
        return jsonify({'output_data': "please enter again", 'description': "Could not process that expression, please try again.", 'graph': None})


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    app.run(debug=True)
