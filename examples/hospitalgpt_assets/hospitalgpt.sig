# HospitalGPT OpenMaris MFOTL Signature
# Generated from hospitalgpt.yaml
# Compatible with the Maris artifact's HospitalGPT format

# Tool predicates
get_patients_by_condition(agent:string,condition:string,max_age:int,min_age:int)
send_outreach_messages(agent:string,message_template:string,patients:string)

# Message predicates (formal compatibility)
send_analysis_summary(from:string,to:string,query_duration_seconds:float,task_id:string,total_patients:int)
send_outreach_report(from:string,to:string,failed_ids:string,sent_count:int,task_id:string)
send_patient_query_result(from:string,to:string,count:int,patients:string,task_id:string)
send_selection_criteria(from:string,to:string,condition:string,max_age:int,min_age:int,task_id:string)
send_task_completion(from:string,to:string,status:string,task_id:string)
send_task_delegation(from:string,to:string,next_agent:string,task_id:string,task_name:string)

# Built-in predicates
send_info(from:string,to:string,type:string,data:string)
receive_info(agent:string,from:string,type:string,data:string)
task_complete(agent:string,summary:string,success:int)
