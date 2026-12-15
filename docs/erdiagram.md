```mermaid
erDiagram
AnnotationSet {
    date created_on  
    string label_column  
    string source_file  
    string tool_version  
}
DiseaseAnnotation {
    integer candidates_considered  
    ConfidenceLevel confidence  
    string family  
    stringList icd10_codes  
    stringList icd11_codes  
    MorphologyNote icdo3_morphology_note  
    string icdo3_morphology_text  
    string icdo3_topography_text  
    string input_label  
    MatchMethod match_method  
    uriorcurie mondo_id  
    uriorcurie ncit_id  
    boolean needs_review  
    string normalized_label  
    string notes  
    stringList omim_ids  
    uriorcurie orphanet_id  
    string review_reason  
    string row_id  
    integer tier  
    stringList umls_cuis  
}
Icdo3Criterion {
    stringList excluded_topography  
    stringList morphology  
    stringList topography  
}

AnnotationSet ||--}o DiseaseAnnotation : "annotations"
DiseaseAnnotation ||--}o Icdo3Criterion : "icdo3_criteria"

```

