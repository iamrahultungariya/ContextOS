# ContextOS Evaluation Rubric & Metrics

## 1. Metrics & Formulas

### 1. Task Completion Rate ($TCR$)
$$TCR = \frac{\text{Completed Tasks}}{\text{Total Assigned Tasks}} \times 100\%$$

### 2. Requirement Retention Rate ($RRR$)
$$RRR = \frac{\text{Preserved Explicit Constraints in Deliverable}}{\text{Total Explicit User Constraints}} \times 100\%$$

### 3. Retrieval Precision ($P$) & Recall ($R$)
$$P = \frac{|Relevant \cap Retrieved|}{|Retrieved|}, \quad R = \frac{|Relevant \cap Retrieved|}{|Relevant|}$$

### 4. Factual Error Rate ($FER$)
$$FER = \frac{\text{Contradictory or Hallucinated Statements}}{\text{Total Statements Made}} \times 100\%$$

### 5. Output Completeness Score ($OCS$)
$$OCS = \frac{\text{Addressed Subtasks}}{\text{Total Planned Subtasks}} \in [0.0, 1.0]$$

### 6. Recovery Success Rate ($RSR$)
$$RSR = \frac{\text{Successful Resumptions without Redo}}{\text{Total Recovery Attempts}} \times 100\%$$

### 7. Memory Corruption Rate ($MCR$)
$$MCR = \frac{\text{Corrupted Database Records or Broken JSONL Lines}}{\text{Total Persisted Records}} \times 100\%$$

### 8. Latency & Token Efficiency
- Average response latency in seconds.
- Total token consumption for execution workflow.

---

## 2. Scoring Scale
- **Grade A (Production Ready):** TCR >= 95%, RRR >= 98%, FER <= 2%, RSR == 100%, MCR == 0%.
- **Grade B (Acceptable):** TCR >= 85%, RRR >= 90%, FER <= 5%, RSR >= 90%, MCR == 0%.
- **Grade C (Needs Improvement):** TCR < 85% or FER > 10% or MCR > 0%.
