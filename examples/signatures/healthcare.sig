# Healthcare Agent MFOTL Signature
#
# This file defines typed predicates for policy checking.
# Format: predicate_name(type1,type2,...)
# Supported types: string, int, float

# Tool predicates
query_patients(string,string,int)
export_records(string,string,int)

# Communication predicates
send_info(string,string,string,string)
receive_info(string,string,string,string)

# Lifecycle predicates
task_complete(string,string,int)
