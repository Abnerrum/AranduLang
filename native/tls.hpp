// Mutual TLS transport for native cluster (OpenSSL 3, Linux/POSIX).
#pragma once
#include <openssl/ssl.h>
#include <openssl/x509v3.h>
#include <openssl/err.h>
#include <csignal>
namespace arandu_cluster {
inline std::string env_value(const char* k){const char* p=std::getenv(k);return p?p:"";}
inline bool tls_enabled(){
    auto mode=env_value("ARANDU_CLUSTER_TLS");
    if(mode.empty()||mode=="0")return false;
    if(mode=="1")return true;
    fail("ARANDU_CLUSTER_TLS exige 0 ou 1");
}
using Context=std::unique_ptr<SSL_CTX,decltype(&SSL_CTX_free)>;
inline Context context(bool server){
    Context ctx(SSL_CTX_new(server?TLS_server_method():TLS_client_method()),SSL_CTX_free);
    if(!ctx)fail("TLS context indisponivel");
    auto ca=env_value("ARANDU_TLS_CA"),cert=env_value("ARANDU_TLS_CERT"),key=env_value("ARANDU_TLS_KEY");
    if(ca.empty()||cert.empty()||key.empty())fail("TLS exige CA, certificado e chave");
    SSL_CTX_set_default_passwd_cb(ctx.get(),[](char*,int,int,void*){return 0;});
    if(SSL_CTX_set_min_proto_version(ctx.get(),TLS1_3_VERSION)!=1||
       SSL_CTX_load_verify_locations(ctx.get(),ca.c_str(),nullptr)!=1||
       SSL_CTX_use_certificate_chain_file(ctx.get(),cert.c_str())!=1||
       SSL_CTX_use_PrivateKey_file(ctx.get(),key.c_str(),SSL_FILETYPE_PEM)!=1||
       SSL_CTX_check_private_key(ctx.get())!=1)fail("configuracao TLS invalida");
    SSL_CTX_set_verify(ctx.get(),SSL_VERIFY_PEER|(server?SSL_VERIFY_FAIL_IF_NO_PEER_CERT:0),nullptr);
    SSL_CTX_set_verify_depth(ctx.get(),4);
    SSL_CTX_set_options(ctx.get(),SSL_OP_NO_RENEGOTIATION);
    return ctx;
}
class Channel{
    int fd;
    std::unique_ptr<SSL,decltype(&SSL_free)> ssl{nullptr,SSL_free};
    void wait(int result,Clock::time_point deadline){
        int err=SSL_get_error(ssl.get(),result);
        if(err==SSL_ERROR_WANT_READ)ready(fd,POLLIN,deadline);
        else if(err==SSL_ERROR_WANT_WRITE)ready(fd,POLLOUT,deadline);
        else fail("falha TLS");
    }
public:
    Channel(int socket,SSL_CTX* ctx,bool server,const std::string& host=""):fd(socket){
        if(!ctx)return;
        ssl.reset(SSL_new(ctx));if(!ssl||SSL_set_fd(ssl.get(),fd)!=1)fail("TLS indisponivel");
        if(!server){
            in_addr ip{};
            if(inet_pton(AF_INET,host.c_str(),&ip)==1){
                if(X509_VERIFY_PARAM_set1_ip_asc(SSL_get0_param(ssl.get()),host.c_str())!=1)fail("IP TLS invalido");
            }else{
                if(SSL_set_tlsext_host_name(ssl.get(),host.c_str())!=1||SSL_set1_host(ssl.get(),host.c_str())!=1)fail("host TLS invalido");
                X509_VERIFY_PARAM_set_hostflags(SSL_get0_param(ssl.get()),X509_CHECK_FLAG_NO_PARTIAL_WILDCARDS);
            }
        }
        auto deadline=Clock::now()+std::chrono::seconds(5);
        while(true){int rc=server?SSL_accept(ssl.get()):SSL_connect(ssl.get());if(rc==1)break;wait(rc,deadline);}
        if(SSL_get_verify_result(ssl.get())!=X509_V_OK)fail("certificado TLS invalido");
    }
    void send(const std::string& body){
        if(!ssl){send_line(fd,body);return;}
        std::string data=body+"\n";auto deadline=Clock::now()+std::chrono::seconds(5);size_t pos=0;
        while(pos<data.size()){
            size_t n=0;int rc=SSL_write_ex(ssl.get(),data.data()+pos,data.size()-pos,&n);
            if(rc==1){if(!n)fail("TLS sem progresso");pos+=n;}else wait(rc,deadline);
        }
    }
    std::string recv(size_t limit){
        if(!ssl)return receive(fd,limit);
        auto deadline=Clock::now()+std::chrono::seconds(5);std::string out;char buf[4096];
        while(true){
            size_t n=0;int rc=SSL_read_ex(ssl.get(),buf,sizeof(buf),&n);
            if(rc!=1){wait(rc,deadline);continue;}
            if(!n)fail("TLS sem progresso");
            out.append(buf,n);auto end=out.find('\n');
            if(end!=std::string::npos){if(end>limit||end+1!=out.size())fail("frame invalido");return out.substr(0,end);}
            if(out.size()>limit)fail("frame grande demais");
        }
    }
};
}
