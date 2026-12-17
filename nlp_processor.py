#using spacy library from nlp ,it contains the langauge processing tools 
#en_core_web_sm for pretrained English language model 
from html import entities

import spacy

nlp = spacy.load("en_core_web_sm")
#for loading pretrained model 

def process_query(query):
    doc = nlp(query)#for processing the input sentence

    print("\nNLP Analysis:")

    for token in doc:
        print(token.text, ":", token.pos_)
        #token.text gives original token , pos for returning the part of speech of the token

        # Named Entity Recognition
    entities = []

    for ent in doc.ents: #predeined identities by spaCy
        entities.append({
            "text": ent.text,#returns the name of the entity
            "label": ent.label_#returns the category of the entity
        })

    # Keyword Extraction
    keywords = []

    for token in doc:
        if not token.is_stop and not token.is_punct:#checks the token if it is stopw word or punctutaion or not 
            if token.pos_ in ["NOUN", "PROPN", "ADJ", "VERB"]:
                keywords.append(token.text)#filtering

    # Extract common nouns for query expansion
    nouns = []

    for token in doc:
        if token.pos_ == "NOUN" and not token.is_stop:
            if not token.ent_type_:
                nouns.append(token.lemma_.lower())#lemmatization         

    # Return extracted information
    return {
    "entities": entities,
    "keywords": keywords,
    "nouns": nouns
}